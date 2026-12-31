"""Recruitment GAP REPORTS in the HR Excels' own structure (15-Dec-2026, V64150: "I need all these gap reports in the above format and in
the same path ... if you can't find the data of something leave them blank, we will work on that later"; the format = OFFER LETTER ISSUE -
GAP REPORT, rs_offergap.py). Each is ONE report in Retail Support > DEPT STRUCTURE > 03-RETAIL HR > Recruitment (deploy/
add_hr_offer_reports.sql), in the Retail Recruitment Tracker's page design (rs_live.LivePack), its columns those of the Excel, data
only from Snowflake; a column Snowflake has no source for is in the layout, blank. The Excels' unnamed helper columns (month text,
yellow separators) are left out.

  /offer-letter-tat-gap-report   OFFER LETTER TAT GAP REPORT 19-09-2026.xlsx    one row per candidate with an offer (LOI) stage: LOI BGT /
                                 ACT and GAP = days late ("n DAY AGING", "ON TIME", "OFFER LETTER PENDING")
  /offer-letter-acceptance       OFFER LETTER ACCEPTANCE - 04 NOV-2026.xlsx     the OFFER LETTER ISSUE rows + joining / acceptance columns
  /offer-not-join-gap-report     OFFER OR NOT JOIN CANDIDATES GAP REPORT.xlsx   its visible sheets: SUMMARY and MONTH WISE SUMMARY (zone
                                 one liners, SM & ASM / SM / ASM blocks), RECURITMENT TRACKER (every candidate), HOLD (salary
                                 negotiation and approval)

DATA (BASE): the tracker's source (mis_hr_recruit_explorers.SRC: V2RETAIL.RETAIL_HUB.RC_CANDIDATES + RC_STAGES, live) +
  contact no. / e-mail  BRONZE.HRMS_EMP_MASTER by the joining e-code (the recruitment app keeps no contact details: blank until joined)
  ZONE                  the store hierarchy's zone (rs_hier.HIER) most of that state's stores are in (the app has no store code)
                        (two zones with as many stores: the first by code - MODE() took either, so the zone figures moved between refreshes)
  salaries              monthly gross: SAL-NEG stage current / offered CTC, else the candidate's CURRENT CTC (LPA under 100 -> monthly)
  month                 the candidate's month = INTERVIEW-2 ACT date, else INT-1, else the date the candidate was entered
Summary counts (candidates): DOCUMENTATION BGT = has a documents stage, RECEIVED / PENDING / CANDIDATE REJECTED / HOLD = its result;
BGV, SALARY NEGOTIATION likewise (APPROVED includes Exception approved); OFFER LETTER BGT = has an offer stage, DONE = issued (or
exception approved), PENDING = the rest; JOINING BGT = offer done, JOINED / BACKOUT / HOLD = the candidate's status, TO BE JOINED =
offer done and still active. SM / ASM = selected for (else applied for) SM / ASM.
ACCESS: HR, EXEC and PLATFORM only (candidate CTCs and contacts; app.py includes the routers with hr_only)."""
from . import mis_hr_recruit_explorers as rc
from . import rs_hier
from .rs_live import SUMMARY, LivePack, nat, ol_col, ol_measures, summary_sheet, summary_sql, with_ol

_V = "COALESCE(SAL_CURRENT, CURRENT_CTC)"   # entered as LPA (< 100), annual (>= 1 lakh) or monthly -> monthly gross
_PREV = "IFF(%s < 100, ROUND(%s * 100000 / 12), IFF(%s >= 100000, ROUND(%s / 12), %s))" % (_V, _V, _V, _V, _V)
_GROWTH = "IFF(%s > 0 AND SAL_OFFERED > 0, SAL_OFFERED / %s - 1, NULL)" % (_PREV, _PREV)
_ECODE = "UPPER(TRIM(COALESCE(rc.JN_ECODE, rc.JOINED_ECODE)))"
BASE = f"""(
SELECT rc.*, h.MOB AS HR_MOBILE, h.EM AS HR_EMAIL, z.ZONE AS ZONE_CD,
       COALESCE(rc.INT2_ACT, rc.INT1_ACT, rc.CREATED_ON) AS CAND_MONTH_DT,
       IFF(UPPER(COALESCE(rc.SELECTED_FOR, rc.APPLIED_FOR)) LIKE 'ASM%', 'ASM',
           IFF(UPPER(COALESCE(rc.SELECTED_FOR, rc.APPLIED_FOR)) LIKE 'SM%', 'SM', NULL)) AS DESG2
FROM {rc.SRC}
LEFT JOIN (SELECT UPPER(TRIM("Ecode")) AS EC, REGEXP_REPLACE(TRIM("MOBILE"::STRING), '\\\\.0+$', '') AS MOB,
                  NULLIF(TRIM("EMAIL ADDRESS"::STRING), '') AS EM
           FROM V2RETAIL.BRONZE.HRMS_EMP_MASTER WHERE NULLIF(TRIM("Ecode"), '') IS NOT NULL
           QUALIFY ROW_NUMBER() OVER (PARTITION BY UPPER(TRIM("Ecode")) ORDER BY "MOBILE" DESC NULLS LAST) = 1) h ON h.EC = {_ECODE}
LEFT JOIN (SELECT STATE, ZONE FROM {rs_hier.HIER} x WHERE STATE IS NOT NULL AND ZONE IS NOT NULL GROUP BY STATE, ZONE
           QUALIFY ROW_NUMBER() OVER (PARTITION BY STATE ORDER BY COUNT(*) DESC, ZONE) = 1) z ON z.STATE = rc.STATE
) b"""

_BLUE, _NAVY, _DIM, _BLUE4 = "#DDEBF7", "#1F4E78", "#FFF2CC", "#4472C4"
_OFFERED = "OFFER_STATUS IN ('Issued', 'Exception approved')"


def _col(col, name, fmt="text", groups=(), bg=_BLUE, fg=None):
    c = {"col": col, "groups": list(groups), "name": name, "fmt": fmt, "bg": bg, "gbg": [bg] * len(groups)}
    if fg:
        c["fg"] = fg
    if fmt == "pct":
        c["dp"] = 1   # a growth, not a score: no red / green
    return c


def _detail_sql(cols, where, order):
    """cols = (col, SQL or None); None -> a blank column (no source in Snowflake)."""
    sel = ", ".join("%s AS %s" % (sql or "NULL::STRING", col) for col, sql in cols)
    return "SELECT %s FROM %s%s ORDER BY %s" % (sel, BASE, (" WHERE " + where) if where else "", order)


# ---- SUMMARY tab (16-Dec-2026, V64150: "for all gap reports add a summary tab which contains the summary dashboard for each"): KPI
# tiles + TOTAL / territory / zone rows (rs_live.summary_sql) of the report's own candidates (where), its headline counts (meas:
# [(col, heading, SQL aggregate, fmt)]). Zone = the store hierarchy's zone of the candidate's state (ZONE_CD), territory its T-code.
_S_TERR = "IFF(REGEXP_LIKE(ZONE_CD, '^T[0-9]+-.*'), SPLIT_PART(ZONE_CD, '-', 1), IFF(ZONE_CD IS NULL, 'NOT GIVEN', 'NO TERRITORY'))"


def summary(title, where, meas):
    cols = []
    for col, name, _sql, fmt in meas:
        c = _col(col, name, fmt, (), _NAVY, "#FFFFFF")
        c["tile"] = name
        if fmt == "num":
            c["dp"] = 0
        cols.append(c)
    sheet = summary_sheet(title + " - Summary (territory and zone)", cols)
    src = "(SELECT b.*, %s AS S_T, COALESCE(ZONE_CD, 'NOT GIVEN') AS S_Z FROM %s%s) s" % (_S_TERR, BASE, (" WHERE " + where) if where else "")
    return sheet, (lambda: summary_sql(src, "S_T", "S_Z", ["%s AS %s" % (sql, col) for col, _n, sql, _f in meas]))


def ol_extra(meas):
    """The SUMMARY's territory, zone and measures for the list under it (rs_live.with_ol); the same candidates (where)."""
    return [(ol_col("S_T", "TERRITORY"), _S_TERR), (ol_col("S_Z", "ZONE"), "COALESCE(ZONE_CD, 'NOT GIVEN')")] + ol_measures(meas)


def _pack(code, page, tag, source, sheets, sql, summ=None):
    """summ: (where, measures) of its SUMMARY tab, put first."""
    if summ:
        k = sheets[0]["key"]
        sql = dict(sql, **{k: with_ol(sheets[0], sql[k], ol_extra(summ[1]))})
        sheet, fn = summary(tag, *summ)
        sheets, sql = [sheet] + list(sheets), dict({SUMMARY: fn}, **sql)
    spec = {"source": source, "loaded_at": "", "xlsx": True, "sheets": sheets}
    return LivePack(code, "/api/v1" + page, page, spec, tag, lambda s, p=None: rc._read(s, p), sql,
                    "SELECT TO_VARCHAR(MAX(UPDATED_AT), 'DD-Mon-YYYY HH24:MI') FROM %s.RC_CANDIDATES" % rc.HUB)


def _sheet(key, sheet, kind, title, columns, rows=5000):
    depth = 1 + max(len(c["groups"]) for c in columns)   # header rows: the group rows + the column names
    return {"key": key, "sheet": sheet, "kind": kind, "title": title, "depth": depth, "store_col": None, "rows": rows, "export": True,
            "columns": columns}


_SRC_NOTE = ("Recruitment app (RETAIL_HUB.RC_CANDIDATES / RC_STAGES), live; contact no. / e-mail from HRMS once joined; zone from the "
             "store hierarchy by state. A blank cell = not in Snowflake. Salaries monthly gross")

# =================================================================================== OFFER LETTER TAT GAP REPORT
_TAT_GAP = ("CASE WHEN OFFER_ACT IS NULL THEN 'OFFER LETTER PENDING' WHEN DATEDIFF('day', OFFER_BGT, OFFER_ACT) <= 0 THEN 'ON TIME' "
            "ELSE DATEDIFF('day', OFFER_BGT, OFFER_ACT) || ' DAY AGING' END")
_TAT = [  # (col, name, fmt, groups, SQL)
    ("SNO", "S.NO", "num", (), "ROW_NUMBER() OVER (ORDER BY OFFER_BGT, CAND_NO)"),
    ("CAND_NM", "NAME", "text", ("CANDIDATE DETAIL",), "APPLICANT_NM"),
    ("DESG", "SELECTED FOR DESIG", "text", ("CANDIDATE DETAIL",), "COALESCE(SELECTED_FOR, APPLIED_FOR)"),
    ("CUR_CO", "CURRENT COMPANY", "text", ("CANDIDATE DETAIL",), "CC_NAME"),
    ("CO_FIX", "COMPANY", "text", ("CORRECT NAME OF",), None),
    ("QUAL", "HIGHEST QUALIFICATION", "text", (), "EDUCATION"),
    ("CUR_CTC", "CURRENT CTC", "num", (), _PREV),
    ("MOBILE", "CONTACT NO.", "text", (), "HR_MOBILE"),
    ("EMAIL", "EMAIL ID", "text", (), "HR_EMAIL"),
    ("LOI_BGT", "BGT", "date", ("LOI",), "OFFER_BGT"),
    ("LOI_ACT", "ACT", "date", ("LOI",), "OFFER_ACT"),
    ("LOI_GAP", "GAP", "text", ("LOI",), _TAT_GAP),
    ("LOI_ATR", "ATR", "text", ("LOI",), None),
]
TAT = _pack("hrotat", "/offer-letter-tat-gap-report", "Offer Letter TAT Gap Report", _SRC_NOTE + ". GAP = LOI ACT - BGT in days",
            [_sheet("TAT", "OFFER LETTER TAT GAP REPORT", "detail", "Offer Letter TAT Gap Report (offer letters, recruitment app)",
                    [_col(c, n, f, g) for c, n, f, g, _s in _TAT])],
            {"TAT": lambda: _detail_sql([(c, s) for c, _n, _f, _g, s in _TAT], "OFFER_BGT IS NOT NULL", "SNO")},
            ("OFFER_BGT IS NOT NULL", [
                ("S_OFF", "OFFER LETTERS (BGT)", "COUNT(*)", "num"),
                ("S_ISS", "ISSUED", "COUNT_IF(OFFER_ACT IS NOT NULL)", "num"),
                ("S_ONT", "ON TIME", "COUNT_IF(DATEDIFF('day', OFFER_BGT, OFFER_ACT) <= 0)", "num"),
                ("S_LATE", "LATE (AGING)", "COUNT_IF(DATEDIFF('day', OFFER_BGT, OFFER_ACT) > 0)", "num"),
                ("S_PEN", "OFFER LETTER PENDING", "COUNT_IF(OFFER_ACT IS NULL)", "num"),
                ("S_AVG", "AVG DAYS LATE", "ROUND(AVG(IFF(DATEDIFF('day', OFFER_BGT, OFFER_ACT) > 0, DATEDIFF('day', OFFER_BGT, OFFER_ACT), NULL)), 1)", "num"),
                ("S_ONTP", "ON TIME %", "COUNT_IF(DATEDIFF('day', OFFER_BGT, OFFER_ACT) <= 0) / NULLIF(COUNT_IF(OFFER_ACT IS NOT NULL), 0)", "pct")]))

# =================================================================================== OFFER LETTER ACCEPTANCE
_ACC = [  # (col, name, fmt, SQL) - the Excel's single header row
    ("SNO", "S. No.", "num", "ROW_NUMBER() OVER (ORDER BY CAND_NO)"),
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
    ("MOBILE", "Mobile No ", "text", "HR_MOBILE"),
    ("EMAIL", "E-MAIL ID", "text", "HR_EMAIL"),
    ("TOT_EXP", "Total Experience", "num", "TOTAL_EXP"),
    ("LAST_INC", "Last Increament %", "text", None),
    ("LAST_INC_MON", "Last Increament (Month-Yrs)", "text", None),
    ("PREV_GROSS", "Previous Gross", "num", _PREV),
    ("OFF_GROSS", "Offered Gross", "num", "SAL_OFFERED"),
    ("GROWTH", "Growth %", "pct", _GROWTH),
    ("NEG_DT", "Salary Negotiation Date", "date", "SALARY_ACT"),
    ("NEG_STATUS", "Salary Negotiation Status", "text", "SALARY_STATUS"),
    ("MGMT_RMK", "Management Remarks", "text", "COALESCE(NULLIF(TRIM(SAL_COMM_NOTE), ''), SALARY_REMARKS)"),
    ("OFF_STATUS", "Offer Letter Status", "text", "OFFER_STATUS"),
    ("OFF_DT", "Offer Released Date", "date", "OFFER_ACT"),
    ("JOIN_BGT", "Joining Date (BGT)", "date", "COALESCE(PJ_REV_DT, PREJOIN_BGT, JOINING_BGT)"),
    ("JOIN_ACT", "Joining Date (Act)", "date", "JOINING_ACT"),
    ("ECODE", "Emp Code", "text", "COALESCE(JN_ECODE, JOINED_ECODE)"),
    ("RMK1", "Remarks", "text", "FINAL_STATUS"),
    ("RMK2", "REMARKS", "text", "COALESCE(NULLIF(TRIM(PREJOIN_REMARKS), ''), NULLIF(TRIM(JOINING_REMARKS), ''), STATUS_REASON)"),
    ("V2_ACC", "V2 OFFER ACCEPTANCE ", "text",
     "CASE UPPER(PREJOIN_STATUS) WHEN 'CONFIRMED' THEN 'DONE' WHEN 'BACKOUT' THEN 'BACKOUT' WHEN 'PENDING' THEN 'PENDING' END"),
    ("POLICE", "POLICE VERIFICATION ", "text", "IFF(PJ_POLICE_ACT IS NOT NULL, 'DONE', IFF(PREJOIN_BGT IS NOT NULL, 'PENDING', NULL))"),
    ("RESIGN", "CURRENT COMPANY RESIGNATION", "text", "IFF(PJ_RESIGN_ACT IS NOT NULL, 'DONE', IFF(PREJOIN_BGT IS NOT NULL, 'PENDING', NULL))"),
    ("FOLLOW", "FOLLOW -UP", "date", "PREJOIN_ACT"),
]
ACC = _pack("hroacc", "/offer-letter-acceptance", "Offer Letter Acceptance", _SRC_NOTE,
            [_sheet("ACC", "OFFER LETTER ACCEPTANCE", "detail", "Offer Letter Acceptance (issued offers, recruitment app)",
                    [_col(c, n, f, (), _NAVY, "#FFFFFF") for c, n, f, _s in _ACC])],
            {"ACC": lambda: _detail_sql([(c, s) for c, _n, _f, s in _ACC], _OFFERED, "SNO")},
            (_OFFERED, [
                ("S_OFF", "OFFERS ISSUED", "COUNT(*)", "num"),
                ("S_ACC", "ACCEPTED", "COUNT_IF(UPPER(PREJOIN_STATUS) = 'CONFIRMED')", "num"),
                ("S_PEN", "ACCEPTANCE PENDING", "COUNT_IF(STATUS = 'active' AND COALESCE(UPPER(PREJOIN_STATUS), 'PENDING') = 'PENDING')", "num"),
                ("S_JN", "JOINED", "COUNT_IF(STATUS = 'joined')", "num"),
                ("S_BK", "BACKOUT", "COUNT_IF(STATUS = 'backout')", "num"),
                ("S_ACCP", "ACCEPTANCE %", "COUNT_IF(UPPER(PREJOIN_STATUS) = 'CONFIRMED') / NULLIF(COUNT(*), 0)", "pct")]))

# =================================================================================== OFFER OR NOT JOIN CANDIDATES GAP REPORT
# ---- SUMMARY / MONTH WISE SUMMARY: (block, (heading, condition)) per measure, for SM & ASM, SM and ASM
_R = lambda st, *v: "UPPER(TRIM(%s_STATUS)) IN (%s)" % (st, ", ".join("'%s'" % x for x in v))
_BLOCKS = [
    ("DOCUMENTS STATUS", [("DOCUMENTATION BGT", "DOC_STATUS IS NOT NULL"), ("DOCUMENTS RECEIVED", _R("DOC", "RECEIVED", "DONE")),
                          ("DOCUMENTS PENDING", _R("DOC", "PENDING")), ("CANDIDATE REJECTED", _R("DOC", "REJECTED")),
                          ("HOLD", _R("DOC", "HOLD"))]),
    ("BGV STATUS", [("BGT", "BGV_STATUS IS NOT NULL"), ("APPROVED", _R("BGV", "APPROVED", "EXCEPTION APPROVED")),
                    ("REJECTED", _R("BGV", "REJECTED")), ("HOLD", _R("BGV", "HOLD")), ("PENDING", _R("BGV", "PENDING"))]),
    ("SALARY NEGOTATION STATUS", [("BGT", "SALARY_STATUS IS NOT NULL"), ("DONE", _R("SALARY", "DONE")), ("PENDING", _R("SALARY", "PENDING")),
                                  ("REJECTED", _R("SALARY", "REJECTED")), ("HOLD", _R("SALARY", "HOLD"))]),
    ("OFFER LETTER STATUS", [("BGT", "OFFER_STATUS IS NOT NULL"), ("DONE", _OFFERED),
                             ("PENDING", "OFFER_STATUS IS NOT NULL AND NOT (%s)" % _OFFERED)]),
    ("JOINING STATUS", [("BGT", _OFFERED), ("JOINED", "STATUS = 'joined'"), ("TO BE JOINED", "%s AND STATUS = 'active'" % _OFFERED),
                        ("BACKOUT", "STATUS = 'backout'"), ("HOLD", "%s AND STATUS = 'hold'" % _OFFERED)]),
]
_WHO = [("SM & ASM RECRUITMENT DETAILS", "A", "TRUE"), ("SM RECRUITMENT DETAILS", "S", "DESG2 = 'SM'"),
        ("ASM RECRUITMENT DETAILS", "M", "DESG2 = 'ASM'")]
_MEAS = []   # (col, block heading, group heading, name, condition)
for _who, _p, _wc in _WHO:
    for _bi, (_blk, _items) in enumerate(_BLOCKS):
        for _ii, (_nm, _cond) in enumerate(_items):
            _MEAS.append(("%s%d%d" % (_p, _bi, _ii), _who, _blk, _nm, "(%s) AND (%s)" % (_wc, _cond)))


# 16-Dec-2026 (SUMMARY tab with KPI tiles): this report's SUMMARY is the Excel's own (zone wise) - the SM & ASM block's headline
# counts are its tiles, summed over the zones by the page
_NJ_TILES = {"A00": "DOCUMENTATION BGT", "A01": "DOCUMENTS RECEIVED", "A11": "BGV APPROVED", "A21": "SALARY NEGOTIATION DONE",
             "A31": "OFFER LETTER DONE", "A32": "OFFER LETTER PENDING", "A41": "JOINED", "A42": "TO BE JOINED", "A43": "BACKOUT"}


def _sum_cols(month):
    cols = [_col("ZONE", "ZONE", "text", (), _DIM)] + ([_col("MONTH", "MONTH", "text", (), _DIM)] if month else [])
    for col, who, blk, nm, _c in _MEAS:
        c = _col(col, nm, "num", (who, blk))
        c["sum"] = True
        if not month and col in _NJ_TILES:
            c["tile"] = _NJ_TILES[col]
        cols.append(c)
    return cols


def _sum_sql(month):
    agg = ", ".join("COUNT_IF(%s) AS %s" % (cond, col) for col, _w, _b, _n, cond in _MEAS)
    # no TOTAL row of its own: the page's SUB TOTAL ("sum" columns) is the total, and follows the filters
    zone = "COALESCE(ZONE_CD, 'NOT GIVEN')"
    if not month:   # zones in natural order (T2-Z7 before T2-Z10), NOT GIVEN last
        return "SELECT * FROM (SELECT %s AS ZONE, %s FROM %s GROUP BY 1) ORDER BY %s" % (zone, agg, BASE, nat("ZONE"))
    mon = "DATE_TRUNC('month', CAND_MONTH_DT)"
    return ("SELECT * FROM (SELECT %s AS ZONE, TO_CHAR(%s, 'Mon-YY') AS MONTH, %s AS MD, %s FROM %s GROUP BY 1, 2, 3) ORDER BY %s, MD"
            % (zone, mon, mon, agg, BASE, nat("ZONE")))


# ---- BACKOUT & REJECTED SUMMARY (a hidden sheet of the Excel, 16-Dec-2026 V64150: "add the backout & rejected summary tab"): one row
# per candidate's current company. Its formulas: TTL INTERVIEW = interviews of the company's candidates (here: candidates with an
# interview held), TTL SELECTED = the company's rows in RECURITMENT TRACKER (here: every candidate), TTL OFFERED = LOI status DONE,
# JOINED / TO BE JOINED / BACKOUT / HOLD = the tracker's joining status; "CONT %" = the company's share of that column's total.
_BK_MEAS = [("TTL_INT", "TTL INTERVIEW", "INT1_ACT IS NOT NULL OR INT2_ACT IS NOT NULL OR INT3_ACT IS NOT NULL"),
            ("TTL_SEL", "TTL SELECTED", "TRUE"),
            ("TTL_OFF", "TTL OFFERED", _OFFERED),
            ("TTL_JN", "TTL JOINED", "STATUS = 'joined'"),
            ("TTL_TBJ", "TTL TO BE JOINED", "%s AND STATUS = 'active'" % _OFFERED),
            ("TTL_BK", "TTL BACKOUT", "STATUS = 'backout'"),
            ("TTL_HOLD", "HOLD", "%s AND STATUS = 'hold'" % _OFFERED)]
_BK_PCT = [("P_SEL", "SELECTION CONT %", "TTL_OFF"), ("P_JN", "JOINED CONT %", "TTL_JN"), ("P_TBJ", "TO BE JOINED CONT %", "TTL_TBJ"),
           ("P_BK", "BACKOUT CONT %", "TTL_BK"), ("P_HOLD", "HOLD CONT %", "TTL_HOLD")]   # the Excel's SELECTION CONT % = offered / total offered


def _bk_cols():
    cols = [_col("COMPANY", "COMPANY NAME", "text", (), _BLUE4, "#FFFFFF")]
    for col, nm, _c in _BK_MEAS:
        c = _col(col, nm, "num", (), _BLUE4, "#FFFFFF")
        c["sum"] = True
        cols.append(c)
    for col, nm, _b in _BK_PCT:
        c = _col(col, nm, "pct", (), "#FFFF00")
        c["sum"] = True
        cols.append(c)
    return cols


def _bk_sql():
    agg = ", ".join("COUNT_IF(%s) AS %s" % (cond, col) for col, _n, cond in _BK_MEAS)
    pct = ", ".join("COALESCE(RATIO_TO_REPORT(%s) OVER (), 0) AS %s" % (base, col) for col, _n, base in _BK_PCT)
    # the app has no "correct name of company": group spelling variants (RELIANCE RETAIL LTD. = RELIANCE RETAIL LIMITED = RELIANCE RETAIL)
    nm = ("TRIM(REGEXP_REPLACE(REGEXP_REPLACE(REGEXP_REPLACE(UPPER(CC_NAME), '[.,]', ' '), '\\\\s+', ' '), "
          "'( (PVT|PRIVATE))?( (LTD|LIMITED))?\\\\s*$', ''))")
    return ("SELECT COMPANY, %s, %s FROM (SELECT COALESCE(NULLIF(%s, ''), 'NOT GIVEN') AS COMPANY, %s FROM %s "
            "GROUP BY 1) ORDER BY IFF(COMPANY = 'NOT GIVEN', 1, 0), TTL_SEL DESC, COMPANY"
            % (", ".join(c for c, _n, _x in _BK_MEAS), pct, nm, agg, BASE))


# ---- RECURITMENT TRACKER: every candidate, the sheet's named columns (col, name, fmt, groups, SQL)
_MON = lambda d: "TO_CHAR(%s, 'Mon-YY')" % d
_TRK = [
    ("SNO", "S.NO", "num", (), "ROW_NUMBER() OVER (ORDER BY CAND_NO)"),
    ("SOURCE", "SOURCE", "text", (), "SOURCE"),
    ("RECRUITER", "RECRUITER-NM", "text", (), "ACCOUNTABLE"),
    ("DEPT", "DEPT", "text", (), "SUB_DEPT"),
    ("LOC", "LOC", "text", (), "NULLIF(LOCATION, 'NOT GIVEN')"),
    ("ZONE", "ZONE", "text", (), "ZONE_CD"),
    ("STATE", "STATE", "text", (), "NULLIF(STATE, 'NOT GIVEN')"),
    ("DESG", "DESG", "text", (), "APPLIED_FOR"),
    ("SEL_DESG", "SELECTED FOR DESIG", "text", (), "SELECTED_FOR"),
    ("CUR_STATUS", "CURRENT STATUS", "text", (), "FINAL_STATUS"),
    ("CAND_NM", "NAME", "text", ("CANDIDATE DETAIL",), "APPLICANT_NM"),
    ("CUR_CO", "CURRENT COMPANY", "text", ("CANDIDATE DETAIL",), "CC_NAME"),
    ("CO_FIX", "COMPANY", "text", ("CORRECT NAME OF",), None),
    ("QUAL", "HIGHEST QUALIFICATION", "text", (), "EDUCATION"),
    ("CUR_CTC", "CURRENT CTC", "num", (), _PREV),
    ("MOBILE", "CONTACT NO.", "text", (), "HR_MOBILE"),
    ("EMAIL", "EMAIL ID", "text", (), "HR_EMAIL"),
    ("CALL_DT", "CALLING DT", "date", ("INTERESTED",), "SCREENING_ACT"),
    ("YNP", "Y/N/P", "text", ("INTERESTED",), "IFF(UPPER(SCREENING_STATUS) IN ('SHORTLISTED', 'EXCEPTION APPROVED'), 'Y', NULL)"),
    ("I1_BGT", "BGT", "date", ("INTERVIEW-1 DT",), "INT1_BGT"),
    ("I1_ACT", "ACT", "date", ("INTERVIEW-1 DT",), "INT1_ACT"),
    ("I1_BY", "INTERVIEWER 1", "text", (), "INT1_NM"),
    ("I1_DEPT", "DEPARTMENT OF INTERVIEWER", "text", (), "INT1_DESG"),
    ("I1_STATUS", "STATUS", "text", (), "INT1_STATUS"),
    ("I1_RMK", "REMARK", "text", (), "INT1_REMARKS"),
    ("I2_BGT", "BGT", "date", ("INTERVIEW-2 DT",), "INT2_BGT"),
    ("I2_ACT", "ACT", "date", ("INTERVIEW-2 DT",), "INT2_ACT"),
    ("I2_BY", "INTERVIEWER 2", "text", (), "INT2_NM"),
    ("I2_DEPT", "DEPARTMENT OF INTERVIEWER", "text", (), "INT2_DESG"),
    ("I2_STATUS", "STATUS", "text", (), "INT2_STATUS"),
    ("I2_RMK", "REMARK", "text", (), "INT2_REMARKS"),
    ("REGION", "REGION", "text", (), None),
    ("RESUME", "RESUME HL", "text", (), None),
    ("MONTH", "MONTH", "text", (), _MON("CAND_MONTH_DT")),
    ("DOC_PROF", "PROFESSIONAL DOCS", "text", ("DOCUMENTS VERIFICATION",), None),
    ("DOC_EDU", "EDUCATION CERTIFIATE", "text", ("DOCUMENTS VERIFICATION",), None),
    ("DOC_BANK", "BANK STATEMENT", "text", ("DOCUMENTS VERIFICATION",), None),
    ("DOC_STATUS", "STATUS ", "text", ("DOCUMENTS VERIFICATION",), "DOC_STATUS"),
    ("DOC_RMK", "REMARKS", "text", ("DOCUMENTS VERIFICATION",), "DOC_REMARKS"),
    ("BGV_BGT", "BGT", "date", ("LP BGV-VERIFICATION",), "BGV_BGT"),
    ("BGV_ACT", "ACT", "date", ("LP BGV-VERIFICATION",), "BGV_ACT"),
    ("BGV_STATUS", "STATUS", "text", ("LP BGV-VERIFICATION",), "BGV_STATUS"),
    ("BGV_RMK", "REMARKS", "text", ("LP BGV-VERIFICATION",), "BGV_REMARKS"),
    ("NEG_BY", "FINAL FOR NEGOCIATION", "text", ("SALARY NEGOTIATION",), "SALARY_NM"),
    ("SAL_BGT", "BGT", "num", ("SALARY NEGOTIATION",), "SAL_EXPECTED"),
    ("SAL_ACT", "ACT", "num", ("SALARY NEGOTIATION",), "SAL_OFFERED"),
    ("NEG_DT", "NEGO DATE", "date", ("SALARY NEGOTIATION",), "SALARY_ACT"),
    ("SAL_STATUS", "STATUS ", "text", ("SALARY NEGOTIATION",), "SALARY_STATUS"),
    ("SAL_RMK", "REMARKS", "text", ("SALARY NEGOTIATION",), "SALARY_REMARKS"),
    ("LOI_BGT", "BGT", "date", ("LOI",), "OFFER_BGT"),
    ("LOI_ACT", "ACT", "date", ("LOI",), "OFFER_ACT"),
    ("LOI_STATUS", "STATUS ", "text", ("LOI",), "OFFER_STATUS"),
    ("LOI_RMK", "REMARKS", "text", ("LOI",), "OFFER_REMARKS"),
    ("OFF_CTC", "Rs", "num", ("OFFERED CTC",), "SAL_OFFERED"),
    ("ACC_ACC", "ACCEPTATANCE", "text", ("ACCEPTATION",), "IFF(UPPER(PREJOIN_STATUS) = 'CONFIRMED', 'DONE', UPPER(PREJOIN_STATUS))"),
    ("ACC_RESIGN", "RESIGNATION", "text", ("ACCEPTATION",), "IFF(PJ_RESIGN_ACT IS NOT NULL, 'YES', NULL)"),
    ("ACC_STATUS", "STATUS ", "text", ("ACCEPTATION",), "PREJOIN_STATUS"),
    ("JN_BGT", "BGT", "date", ("JOINING DATE",), "COALESCE(PJ_REV_DT, PREJOIN_BGT, JOINING_BGT)"),
    ("JN_ACT", "ACT", "date", ("JOINING DATE",), "JOINING_ACT"),
    ("JN_STATUS", "STATUS ", "text", ("JOINING DATE",),
     "CASE STATUS WHEN 'joined' THEN 'JOINED' WHEN 'backout' THEN 'BACKOUT' ELSE IFF(%s AND STATUS = 'active', 'TO BE JOINED', NULL) END"
     % _OFFERED),
    ("JN_BGT_M", "MONTH & YEAR", "text", ("BGT JOINING",), _MON("COALESCE(PJ_REV_DT, PREJOIN_BGT, JOINING_BGT)")),
    ("JN_ACT_M", "MONTH & YEAR", "text", ("ACT JOINING",), _MON("JOINING_ACT")),
    ("RMK", "REMARKS", "text", ("REMARKS",), "COALESCE(NULLIF(TRIM(HR_REMARKS), ''), STATUS_REASON)"),
    ("ATR_STATUS", "STATUS", "text", ("ATR",), None),
    ("ATR_ACTION", "ACTION", "text", ("ATR",), None),
    ("ATR_RMK", "REMARKS", "text", ("ATR",), None),
]

# ---- HOLD: candidates who reached salary negotiation, the approval sheet's columns
_HOLD = [
    ("SNO", "S.NO", "num", (), "ROW_NUMBER() OVER (ORDER BY SALARY_ACT, CAND_NO)"),
    ("SOURCE", "SOURCE", "text", (), "SOURCE"),
    ("RECRUITER", "RECRUITER-NM", "text", (), "ACCOUNTABLE"),
    ("DEPT", "DEPT", "text", (), "SUB_DEPT"),
    ("LOC", "LOC", "text", (), "NULLIF(LOCATION, 'NOT GIVEN')"),
    ("ZONE", "ZONE", "text", (), "ZONE_CD"),
    ("STATE", "STATE", "text", (), "NULLIF(STATE, 'NOT GIVEN')"),
    ("APPLIED", "APPLIED", "text", (), "APPLIED_FOR"),
    ("V2_OFF", "V2 OFFERED", "text", (), "SELECTED_FOR"),
    ("CUR_STATUS", "CURRENT STATUS", "text", (), "FINAL_STATUS"),
    ("CAND_NM", "NAME", "text", ("CANDIDATE DETAIL",), "APPLICANT_NM"),
    ("CUR_CO", "CURRENT COMPANY", "text", ("CORRECT NAME OF",), "CC_NAME"),
    ("PREV_CO2", "PREVIOUS COMPANY-2", "text", (), "PC1_NAME"),
    ("QUAL", "HIGHEST QUALIFICATION", "text", (), "EDUCATION"),
    ("EXP", "EXPERINCE", "num", (), "TOTAL_EXP"),
    ("CUR_GROSS", "CURRENT GROSS SALARY", "num", (), _PREV),
    ("LAST_INC", "LAST INCREMENT (%)", "text", (), None),
    ("INC_MON", "INC. YR-MNTH", "text", (), None),
    ("OFF_GROSS", "OFFERED GROSS SALARY", "num", (), "SAL_OFFERED"),
    ("GROWTH", "GROWTH %", "pct", (), _GROWTH),
    ("RMK", "REMARKS", "text", (), "SALARY_REMARKS"),
    ("MOBILE", "CONTACT NO.", "text", (), "HR_MOBILE"),
    ("EMAIL", "EMAIL ID", "text", (), "HR_EMAIL"),
    ("APPR_DT", "APPROVAL DATE", "date", (), None),
    ("NEG_DT", "NEGO DATE", "date", (), "SALARY_ACT"),
    ("NEG_STATUS", "STATUS ", "text", (), "SALARY_STATUS"),
    ("NEG_RMK", "REMARKS", "text", (), "COALESCE(NULLIF(TRIM(SAL_COMM_NOTE), ''), SALARY_REMARKS)"),
    ("MGMT", "MANAGEMENT STATUS", "text", (), "IFF(SAL_COMM_APPROVED = 'Y', 'APPROVED', NULL)"),
    ("FINAL", "FINAL STATUS OFFER LETTER", "text", (), "IFF(%s, 'OFFER LETTER ISSUED', UPPER(OFFER_STATUS))" % _OFFERED),
]

# the SUMMARY's zone and its SM & ASM block (the cards and charts) on every candidate of RECURITMENT TRACKER, hidden
_TRK_OL = [(ol_col("S_Z", "ZONE"), "COALESCE(ZONE_CD, 'NOT GIVEN')")] + [
    (ol_col(col, nm, "num", (who, blk)), "IFF(%s, 1, 0)" % cond) for col, who, blk, nm, cond in _MEAS if col[0] == "A"]
_TRK_SHEET = _sheet("TRACKER", "RECURITMENT TRACKER", "detail", "Recruitment Tracker (every candidate, recruitment app)",
                    [_col(c, n, f, g) for c, n, f, g, _s in _TRK])
_trk_sql = with_ol(_TRK_SHEET, lambda: _detail_sql([(c, s) for c, _n, _f, _g, s in _TRK], None, "SNO"), _TRK_OL)

NOTJOIN = _pack(
    "hronj", "/offer-not-join-gap-report", "Offer or Not Join Candidates Gap Report",
    _SRC_NOTE + ". Summary counts = candidates; SM / ASM = selected for (else applied for); month = interview-2 date",
    [_sheet("SUMMARY", "SUMMARY", "one", "Recruitment Tracker Summary Sheet - zone wise", _sum_cols(False), 100),
     _sheet("MONTH", "MONTH WISE SUMMARY", "one", "Recruitment Tracker Summary Sheet - zone and month wise", _sum_cols(True), 500),
     _sheet("BACKOUT", "BACKOUT & REJECTED SUMMARY", "one", "Backout & Rejected Summary - current company wise", _bk_cols(), 1000),
     _TRK_SHEET,
     _sheet("HOLD", "HOLD", "detail", "Retail Recruitment Report - salary negotiation and approval",
            [_col(c, n, f, g) for c, n, f, g, _s in _HOLD])],
    {"SUMMARY": lambda: _sum_sql(False), "MONTH": lambda: _sum_sql(True), "BACKOUT": _bk_sql,
     "TRACKER": _trk_sql,
     "HOLD": lambda: _detail_sql([(c, s) for c, _n, _f, _g, s in _HOLD], "SALARY_STATUS IS NOT NULL", "SNO")})

# =================================================================================== OFFERED SALARY STRUCTURE GAP
# candidates who reached salary negotiation; GROWTH = "GAP" when offered gross is over 20% above the current (the Excel's rule, in its
# GAP REMARKS); BGT = the salary the candidate expects (the recruitment app keeps no V2 budget slab)
_SALGAP = [
    ("SNO", "S.NO", "num", (), "ROW_NUMBER() OVER (ORDER BY SALARY_ACT, CAND_NO)"),
    ("CAND_NM", "NAME", "text", ("CANDIDATE DETAIL",), "APPLICANT_NM"),
    ("DESG", "SELECTED FOR DESIG", "text", ("CANDIDATE DETAIL",), "COALESCE(SELECTED_FOR, APPLIED_FOR)"),
    ("CUR_CO", "CURRENT COMPANY", "text", ("CANDIDATE DETAIL",), "CC_NAME"),
    ("CO_FIX", "COMPANY", "text", ("CORRECT NAME OF",), None),
    ("QUAL", "HIGHEST QUALIFICATION", "text", (), "EDUCATION"),
    ("CUR_CTC", "CURRENT CTC", "num", (), _PREV),
    ("MOBILE", "CONTACT NO.", "text", (), "HR_MOBILE"),
    ("EMAIL", "EMAIL ID", "text", (), "HR_EMAIL"),
    ("SAL_BGT", "BGT", "num", ("SALARY NEGOTIATION",), "SAL_EXPECTED"),
    ("SAL_ACT", "ACT", "num", ("SALARY NEGOTIATION",), "SAL_OFFERED"),
    ("GROWTH", "GROWTH", "text", ("SALARY NEGOTIATION",), "IFF(%s > 0.2, 'GAP', NULL)" % _GROWTH),
    ("GAP_RMK", "GAP REMARKS", "text", ("SALARY NEGOTIATION",), "'ABOVE 20% SALARY GROWTH IS COUNT GAP'"),
    ("STATUS", "STATUS ", "text", ("SALARY NEGOTIATION",), "UPPER(SALARY_STATUS)"),
    ("RMK", "REMARKS", "text", ("SALARY NEGOTIATION",), "COALESCE(NULLIF(TRIM(SAL_COMM_NOTE), ''), SALARY_REMARKS)"),
]
SALGAP = _pack("hrosal", "/offered-salary-structure-gap", "Offered Salary Structure Gap",
               _SRC_NOTE + ". BGT = expected salary; GAP = offered over 20% above current",
               [_sheet("SAL", "OFFERED SALARY STRUCTURE GAP", "detail", "Offered Salary Structure Gap (salary negotiation, recruitment app)",
                       [_col(c, n, f, g) for c, n, f, g, _s in _SALGAP])],
               {"SAL": lambda: _detail_sql([(c, s) for c, _n, _f, _g, s in _SALGAP], "SALARY_STATUS IS NOT NULL", "SNO")},
               ("SALARY_STATUS IS NOT NULL", [
                   ("S_N", "CANDIDATES", "COUNT(*)", "num"),
                   ("S_GAP", "GAP (GROWTH OVER 20%)", "COUNT_IF(%s > 0.2)" % _GROWTH, "num"),
                   ("S_OK", "WITHIN 20%", "COUNT_IF(%s <= 0.2)" % _GROWTH, "num"),
                   ("S_NA", "GROWTH NOT KNOWN", "COUNT_IF(%s IS NULL)" % _GROWTH, "num"),
                   ("S_OFF", "OFFER ISSUED", "COUNT_IF(%s)" % _OFFERED, "num"),
                   ("S_AVG", "AVG GROWTH %", "AVG(%s)" % _GROWTH, "pct")]))

# =================================================================================== Salary Negotiation Tracker
# its 'salary negotiation sheet' (the 'sop' and 'Salary Budget' sheets are fixed approval rules / budget slabs, not data)
_SNT_BLUE = _BLUE4
_SNT = [
    ("NEG_DT", "Date", "date", (), "SALARY_ACT"),
    ("CAND_NM", "Candidate Name", "text", (), "APPLICANT_NM"),
    ("MOBILE", "Number", "text", (), "HR_MOBILE"),
    ("EMAIL", "Mail ID", "text", (), "HR_EMAIL"),
    ("STATE", "State", "text", (), "NULLIF(STATE, 'NOT GIVEN')"),
    ("CUR_CO", "Company Name", "text", (), "CC_NAME"),
    ("CUR_EXP", "Current Company Experience", "num", (), None),
    ("TOT_EXP", "Total Experience", "num", (), "TOTAL_EXP"),
    ("CUR_GROSS", "Current Gross Salary", "num", (), _PREV),
    ("OFF_GROSS", "Offered Gross Salary", "num", (), "SAL_OFFERED"),
    ("DIFF", "Diff. Amount", "num", (), "IFF(%s > 0 AND SAL_OFFERED > 0, SAL_OFFERED - %s, NULL)" % (_PREV, _PREV)),
    ("GROWTH", "Growth Percentage", "pct", (), _GROWTH),
    ("APPR_DT", "Management Approval Date", "date", (), None),
    ("APPR", "Approved / Reject", "text", ("Status",),
     "IFF(SAL_COMM_APPROVED = 'Y', 'Approved', IFF(UPPER(SALARY_STATUS) = 'REJECTED', 'Reject', NULL))"),
    ("DOJ", "DOJ", "date", (), "COALESCE(JOINING_ACT, PJ_REV_DT, PREJOIN_BGT, JOINING_BGT)"),
    ("STATUS", "Status", "text", (),
     "CASE WHEN STATUS = 'joined' THEN 'Joined' WHEN STATUS = 'backout' THEN 'Backout' WHEN %s THEN 'Offer Released' "
     "ELSE 'Salary ' || SALARY_STATUS END" % _OFFERED),
    ("RMK", "Remarks", "text", (), "COALESCE(NULLIF(TRIM(SAL_COMM_NOTE), ''), SALARY_REMARKS)"),
]
SNT = _pack("hrosnt", "/salary-negotiation-tracker", "Salary Negotiation Tracker",
            _SRC_NOTE + ". Diff. Amount = offered - current gross",
            [_sheet("SNT", "salary negotiation sheet", "detail", "Salary Negotiation Tracker (recruitment app)",
                    [_col(c, n, f, g, _SNT_BLUE, "#FFFFFF") for c, n, f, g, _s in _SNT])],
            {"SNT": lambda: _detail_sql([(c, s) for c, _n, _f, _g, s in _SNT], "SALARY_STATUS IS NOT NULL",
                                        "NEG_DT DESC NULLS LAST, CAND_NM")},
            ("SALARY_STATUS IS NOT NULL", [
                ("S_N", "NEGOTIATIONS", "COUNT(*)", "num"),
                ("S_APP", "APPROVED", "COUNT_IF(SAL_COMM_APPROVED = 'Y')", "num"),
                ("S_REJ", "REJECTED", "COUNT_IF(UPPER(SALARY_STATUS) = 'REJECTED')", "num"),
                ("S_PEN", "PENDING", "COUNT_IF(UPPER(SALARY_STATUS) = 'PENDING')", "num"),
                ("S_OFF", "OFFER RELEASED", "COUNT_IF(%s)" % _OFFERED, "num"),
                ("S_JN", "JOINED", "COUNT_IF(STATUS = 'joined')", "num"),
                ("S_DIFF", "AVG DIFF. AMOUNT", "ROUND(AVG(IFF(%s > 0 AND SAL_OFFERED > 0, SAL_OFFERED - %s, NULL)))" % (_PREV, _PREV), "num"),
                ("S_AVG", "AVG GROWTH %", "AVG(%s)" % _GROWTH, "pct")]))

PACKS = [TAT, ACC, NOTJOIN, SALGAP, SNT]
PAGES = {"/offer-letter-tat-gap-report": "offertat.html", "/offer-letter-acceptance": "offeracc.html",
         "/offer-not-join-gap-report": "offernotjoin.html", "/offered-salary-structure-gap": "offersal.html",
         "/salary-negotiation-tracker": "salnego.html"}
hr_only = rc.hr_only
