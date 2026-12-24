"""PAN INDIA KARMA ISSUE TRACKER (24-Dec-2026, V64150: "THIS EXCEL IS MY REPORT FORMAT \\\\retail\\01-RETAIL OPERATION\\00-PAN INDIA\\
13-ISSUE TRACKER\\2026-12\\PAN INDIA KARMA ISSUE TRACKER 23-12-2026.xlsb - EACH SHEET WILL BE TABS, KEEP THE SAME STRUCTURE AND COLOR
FORMAT SAME, Retail Support > ISSUE TRACKER, ONE-LINER AND DETAILED REPORT"): one page /pan-india-karma-issue-tracker, a tab per visible
sheet of the workbook, in its order, with its columns, header colours (Office theme: headings accent1 +80% DAE3F3, sub-headings and
total rows accent2 +80% FBE5D6, PENDING accent2 +40% F4B183, overaged headings red) and its yellow spacer columns (drawn as a yellow bar,
column "sep"):

  TERITORY WISE        territory (T1 / T2) x the measures below; the Excel calls the columns ZONE / ZM NAME
  ZONE WISE            zone (T1-Z1 ..) x the measures                                     <- the One liner's summary
  CLUSTER WISE         cluster x the measures
  ST_ONE_LINER         store x the measures (+ PLANNED / DELEGATE / REOPEN)               <- the One liner's list
  ST DEPT-WISE         store x department (Karma's Category): TD RAISE, YD CLOSED, MTD RAISE, MYD CLOSED, PENDING, YYD CLOSED, WIP
  TREND                store x YD / L7D / L30D raised and closed, pending, pending >30 days, oldest pending ageing; the sheet's two
                       side tables are their own tabs: TREND - CLUSTER WISE, TREND - ZONE WISE
  ZN-DPT WISE SUMMARY  department x PAN INDIA + each zone: TD RAISE, PEND, WIP, DONE
  DETAILS              every Karma issue, the Excel's DETAILS columns                     <- the Detailed link
The Excel's hidden sheets (REG DEPT-WISE, CLUSTER DEPT-WISE) and the typed ST WORKING / HO WORKING columns of ST_ONE_LINER (action
plan / taken / remarks / status, no source) are left out.

DATA: live from Snowflake, nothing built or scheduled - V2RETAIL.KARMA.ISSUE_REPORT (the Karma issue copy, ~04:00 IST), the store's
territory / zone / cluster and their managers from V2RETAIL.PULSE.V_ORG_STORE_HIERARCHY (STORE_CODE = the issue's STORECODE, which is
also its ASSIGNEDBYECODE - the Excel's key). Read once per sheet and cached (sopchk.CACHE_SECONDS).
The Excel's formulas on live data (dates in IST, "today" = the report date):
  PENDING / WIP / COMPLETED       the issue's Status now (Pending / In Progress / Completed)
  OVERAGED >30 / >60 / >90        Pending and TASKAGEING over 30 / 60 / 90 days
  COMP%                           COMPLETED / (PENDING + WIP + COMPLETED) (the Excel's SUM(F:I) also added the >30 column, a range slip)
  YD RAISED / PENDING / WIP       raised yesterday (/ and still pending / in progress); YD CLOSED = completed yesterday (COMPLETEDDATE)
  MTD (the Excel's MYD) ...       raised this month (the month of yesterday; the Excel had the month typed in, "OCT-26") / of those
                                  still pending / in progress / completed
  TD / MTD OVERAGING              Karma's own OVERAGED status (status_raw; the Excel's columns were #REF!): open issues now / raised
                                  this month
  PLANNED / DELEGATE / REOPEN     #REF! in the Excel and no such status in Karma: shown blank
  TREND                           L7D / L30D = raised (closed) from today - 7 / - 30 to today; pending >30 days = raised before
                                  today - 30 and still pending; OLDEST ISSUE AGEING = the largest TASKAGEING of the store's pending issues
Stores: the active ones in the hierarchy, and any other store with an open issue. Issues raised by a login that is not a store (HO / DC
users) are in DETAILS only.
Library: Reports > Retail Support > ISSUE TRACKER: PAN INDIA KARMA ISSUE TRACKER - ONE LINER (the Retail Support one-liner dashboard,
?view=oneliner: ZONE WISE + the store list) and PAN INDIA KARMA ISSUE TRACKER - DETAILED (every tab, opens DETAILS). Gate: reports.view."""
import time

from fastapi import APIRouter

from . import sopchk
from .itrk import _c, _number, _wrap

PAGE = "/pan-india-karma-issue-tracker"
API = "/api/v1/pan-india-karma-issue-tracker"
TAG = "PAN INDIA KARMA ISSUE TRACKER"

# the workbook's colours (its theme: accent1 4472C4, accent2 ED7D31, accent6 70AD47)
BLU, ORG, ORG4, RED, YEL, CYAN, GRN = "#DAE3F3", "#FBE5D6", "#F4B183", "#FF0000", "#FFFF00", "#00B0F0", "#E2EFDA"

TDY = "TO_DATE(CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP()))"
# one row per Karma issue: the fields the formulas use
ISS = ("SELECT UPPER(TRIM(r.STORECODE)) AS ST, UPPER(r.\"Status\") AS S, UPPER(r.\"status_raw\") AS RAW,"
       " UPPER(TRIM(r.\"Category\")) AS CAT, TO_DATE(CONVERT_TIMEZONE('Asia/Kolkata', r.\"created_at\")) AS CD,"
       " TRY_TO_DATE(r.COMPLETEDDATE, 'DD-Mon-YYYY') AS DD, r.TASKAGEING AS AG, %s AS T FROM V2RETAIL.KARMA.ISSUE_REPORT r" % TDY)
HIER = ("SELECT UPPER(TRIM(STORE_CODE)) AS ST, STORE_NAME AS ST_NM, TERRITORY_CODE AS TER, TERRITORY_EMP_NAME AS TER_NM,"
        " ZONE_CODE AS ZN, ZONE_EMP_NAME AS ZN_NM, CLUSTER_CODE AS CL, CLUSTER_EMP_NAME AS CL_NM, STORE_IS_ACTIVE AS ACT"
        " FROM V2RETAIL.PULSE.V_ORG_STORE_HIERARCHY")
# zone / cluster in the Excel's order: T1-Z1 .. T1-Z6, T2-Z7 .. T2-Z12 (the number, not the text)
ZNUM = "TRY_TO_NUMBER(REGEXP_SUBSTR(%s, 'Z([0-9]+)', 1, 1, 'e'))"
CNUM = "TRY_TO_NUMBER(REGEXP_SUBSTR(%s, 'C([0-9]+)$', 1, 1, 'e'))"

PEN, WIP, COM = "S = 'PENDING'", "S = 'IN PROGRESS'", "S = 'COMPLETED'"
YD, MTD = "CD = T - 1", "CD >= DATE_TRUNC('month', T - 1)"
# measure -> COUNT_IF condition (None: no source, blank)
M = {
    "PEN": PEN, "WIP": WIP, "COM": COM,
    "O30": PEN + " AND AG > 30", "O60": PEN + " AND AG > 60", "O90": PEN + " AND AG > 90",
    "YDR": YD, "YDP": YD + " AND " + PEN, "YDW": YD + " AND " + WIP, "TDO": "RAW = 'OVERAGED'", "YDC": "DD = T - 1 AND " + COM,
    "MR": MTD, "MP": MTD + " AND " + PEN, "MW": MTD + " AND " + WIP, "MO": MTD + " AND RAW = 'OVERAGED'", "MC": MTD + " AND " + COM,
    "TTL": "S IN ('PENDING', 'IN PROGRESS', 'COMPLETED')",
    "PL": None, "DL": None, "RO": None, "MPL": None, "MDL": None, "MRO": None,
}
TTLG, DAYG = "TTL", "TD / YD / MTD"
OVR = [["gt", 0, "bad"]]


def _store_sql():
    """sm: one row per store - the hierarchy + every measure of M."""
    agg = ", ".join("COUNT_IF(%s) AS %s" % (x, k) for k, x in M.items() if x)
    nul = ", ".join("NULL AS %s" % k for k, x in M.items() if not x)
    return ("i AS (%s), h AS (%s), a AS (SELECT ST, %s FROM i GROUP BY ST),"
            " sm AS (SELECT h.*, %s, %s FROM h LEFT JOIN a ON a.ST = h.ST WHERE h.ACT OR COALESCE(a.PEN + a.WIP, 0) > 0)"
            % (ISS, HIER, agg, ", ".join("COALESCE(a.%s, 0) AS %s" % (k, k) for k, x in M.items() if x), nul))


# ---------------------------------------------------------------- TERITORY / ZONE / CLUSTER WISE and ST_ONE_LINER
def _mcol(name, key, grp, bg=BLU, **kw):
    return (_c(name, "num", [grp], [YEL], bg=bg, cw=kw.pop("cw", 72), al="c", **kw), key)


def _level_measures(store=False):
    """[(column, measure key)] after the name columns: COMP%, the TTL block, the TD / YD block, the MTD block (the Excel's order;
    ST_ONE_LINER has its own TTL order and PLANNED / DELEGATE / REOPEN)."""
    comp = _c("COMP%", "pct", [TTLG], [YEL], bg=BLU, cw=62, al="c", sep=YEL)
    out = [(comp, "COMP")]
    if store:
        ttl = [("PENDING", "PEN", BLU, {}), ("IN_PROGRESS", "WIP", BLU, {}),
               ("OVERAGED ISSUES >30 DAYS", "O30", RED, {"rules": OVR, "cw": 92}),
               ("OVERAGED ISSUES >60 DAYS", "O60", RED, {"rules": OVR, "cw": 92}),
               ("OVERAGED ISSUES >90 DAYS", "O90", RED, {"rules": OVR, "cw": 92}),
               ("COMPLETED", "COM", BLU, {}), ("PLANNED", "PL", BLU, {"nosum": True}), ("DELEGATE", "DL", BLU, {"nosum": True}),
               ("REOPEN", "RO", BLU, {"nosum": True})]
    else:
        ttl = [("PENDING", "PEN", BLU, {}), ("WIP", "WIP", BLU, {}),
               ("ST_OVERAGED ISSUES >30 DAYS", "O30", RED, {"rules": OVR, "cw": 98}), ("COMPLETED", "COM", BLU, {}),
               ("ST_OVERAGED ISSUES >60 DAYS", "O60", RED, {"rules": OVR, "cw": 98}),
               ("ST_OVERAGED ISSUES >90 DAYS", "O90", RED, {"rules": OVR, "cw": 98})]
    out += [_mcol(n, k, TTLG, bg, **kw) for n, k, bg, kw in ttl]
    m = "MYD" if store else "MTD"
    day = [("YD RAISED", "YDR"), ("YD PENDING", "YDP"), ("YD WIP", "YDW"), ("TD OVERAGING", "TDO"), ("YD CLOSED", "YDC"),
           ("TD PLANNED", "PL"), ("TD DELEGATE", "DL"), ("TD REOPEN", "RO"),
           (m + " RAISED", "MR"), (m + " PENDING", "MP"), ("MTD WIP", "MW"), ("MTD OVERAGING", "MO"), (m + " CLOSED", "MC"),
           ("MTD PLANNED", "MPL"), ("MTD DELEGATE", "MDL"), ("MTD REOPEN", "MRO")]
    for j, (n, k) in enumerate(day):
        kw = {"sep": YEL} if j in (0, 8) else {}
        if M[k] is None:
            kw["nosum"] = True
        out.append(_mcol(n, k, DAYG, **kw))
    out.append((_c("ISSUES", "num", [TTLG], [YEL], bg=BLU, cw=60, al="c", omit=True), "TTL"))   # COMP%'s denominator (hidden)
    return out


LEVELS = {
    # key: (name columns [(heading, SQL, width)], GROUP BY, ORDER BY)
    "TER": ([("ZONE", "TER", 70), ("ZM NAME", "TER_NM", 170)], "TER, TER_NM", "TER IS NULL, TER"),
    "ZONE": ([("TERITORY", "TER", 70), ("ZONE", "ZN", 75), ("ZONAL NAME", "ZN_NM", 190)], "TER, ZN, ZN_NM",
             "TER IS NULL, TER, %s, ZN" % (ZNUM % "ZN")),
    "CLUSTER": ([("ZONAL", "ZN_NM", 170), ("CLUSTER", "CL", 95), ("CM NM", "CL_NM", 190)], "TER, ZN, ZN_NM, CL, CL_NM",
                "TER IS NULL, TER, %s, ZN, %s, CL" % (ZNUM % "ZN", CNUM % "CL")),
    "STORE": ([("ST_CD", "ST", 62), ("ST_NM", "ST_NM", 150), ("TERITORY", "TER", 70), ("ZONE", "ZN", 70), ("CLUSTER", "CL", 95)], None,
              "TER IS NULL, TER, %s, ZN, %s, CL, ST" % (ZNUM % "ZN", CNUM % "CL")),
}


def _level_layout(key):
    names, _g, _o = LEVELS[key]
    head = [(_c("S.NO.", cw=50, al="c", bg=BLU), None, None)]
    head += [(_c(n, cw=w, bg=BLU, al="c" if w < 100 else None), x, None) for n, x, w in names]
    meas = _level_measures(key == "STORE")
    lay = head + [(c, k, k) for c, k in meas]
    cols = _number([c for c, _x, _k in lay])
    by = {k: c["col"] for c, _x, k in lay if k}
    cols[len(head)]["ratio"] = [by["COM"], by["TTL"]]   # COMP%: the filtered SUB TOTAL / cards recompute it
    return lay


def _level_cols(key):
    return [c for c, _x, _k in _level_layout(key)]


def _level_sql(key):
    lay = _level_layout(key)
    names, grp, order = LEVELS[key]
    ks = [k for _c2, _x, k in lay if k]
    if grp:
        sums = ", ".join(("SUM(%s) AS %s" % (k, k)) if M.get(k) else ("NULL AS %s" % k) for k in ks if k != "COMP")
        rows = "WITH %s SELECT %s, %s FROM sm GROUP BY %s" % (_store_sql(), grp, sums, grp)
    else:
        rows = "WITH %s SELECT * FROM sm" % _store_sql()
    exprs = [x for _n, x, _w in names] + [("COM / NULLIF(TTL, 0)" if k == "COMP" else k) for k in ks]
    tot = [None] * len(names) + [("SUM(COM) / NULLIF(SUM(TTL), 0)" if k == "COMP" else
                                   ("SUM(%s)" % k if M.get(k) else None)) for k in ks]
    return _wrap(rows, order, exprs, tot, "lv")


# ---------------------------------------------------------------- ST DEPT-WISE (store x department)
DEPTS = ["REFURBISHMENT SUPPORT", "IT SUPPORT", "MDM-HO SUPPORT", "B&M SUPPORT", "INVENTORY SUPPORT", "NON-TRADING SUPPORT",
         "HR SUPPORT", "MARKETING SUPPORT", "PLANNING SUPPORT", "ADMIN SUPPORT", "MDM-DC SUPPORT", "DC SUPPORT", "FINANCE SUPPORT",
         "LEGAL SUPPORT", "SCM SUPPORT", "BD SUPPORT", "PROJECT SUPPORT", "NSO SUPPORT",
         # the Excel's last two blocks (test, ADMINISTRATION) have no store issue; Karma's other store categories instead
         "AUDIT SUPPORT", "CMD", "DC_QC SUPPORT"]
# a department block: (heading, condition, PENDING colour)
DBLK = [("TD RAISE", YD), ("YD CLOSED", "DD = T - 1 AND " + COM), ("MTD RAISE", MTD), ("MYD CLOSED", MTD + " AND " + COM),
        ("PENDING", PEN), ("YYD CLOSED", COM), ("WIP", WIP)]
DTOT = [(" TTL PENDING", PEN, ORG4), ("YD CLOSED", "DD = T - 1 AND " + COM, ORG), (" TTL YTD CLOSED", COM, ORG),
        ("TTL WIP", WIP, ORG)]


def _dept_layout():
    """[(column, condition or SQL name)]: the store columns, TOTAL, TTL ISSUES RAISED, then 7 columns a department."""
    lay = [(_c("S.NO.", cw=50, al="c", bg=BLU), None)]
    lay += [(_c(n, cw=w, bg=BLU, al="c" if w < 100 else None), x) for n, x, w in LEVELS["STORE"][0]]
    for j, (n, x, bg) in enumerate(DTOT):
        lay.append((_c(n.strip(), "num", ["TOTAL"], [BLU], bg=bg, cw=78, al="c", **({"sep": YEL} if j == 0 else {})), x))
    lay.append((_c("TTL ISSUES RAISED", "num", ["TOTAL"], [BLU], bg=CYAN, cw=80, al="c"), "TRUE"))
    for d in DEPTS:
        for j, (n, x) in enumerate(DBLK):
            kw = {"sep": YEL} if j == 0 else {}
            if n == "PENDING":
                kw["rules"] = OVR
            lay.append((_c(n, "num", [d], [BLU], bg=ORG4 if n == "PENDING" else ORG, cw=66, al="c", **kw),
                        "CAT = '%s' AND %s" % (d.replace("'", "''"), x)))
    _number([c for c, _x in lay])
    return lay


def _dept_sql():
    lay = _dept_layout()
    nk = len(LEVELS["STORE"][0])
    cnt = lay[1 + nk:]
    agg = ", ".join("COUNT_IF(%s) AS V%d" % (x, i) for i, (_c2, x) in enumerate(cnt))
    rows = ("WITH i AS (%s), h AS (%s), a AS (SELECT ST, %s FROM i GROUP BY ST)"
            " SELECT h.*, %s FROM h LEFT JOIN a ON a.ST = h.ST WHERE h.ACT OR a.V0 + a.V3 > 0"
            % (ISS, HIER, agg, ", ".join("COALESCE(a.V%d, 0) AS V%d" % (i, i) for i in range(len(cnt)))))
    return _wrap(rows, LEVELS["STORE"][2], [x for _n, x, _w in LEVELS["STORE"][0]] + ["V%d" % i for i in range(len(cnt))],
                 [None] * nk + ["SUM(V%d)" % i for i in range(len(cnt))], "dw")


# ---------------------------------------------------------------- TREND (store; the cluster / zone side tables)
L7, L30 = "CD BETWEEN T - 7 AND T", "CD BETWEEN T - 30 AND T"
TRD = [("YD RAISED", YD, ORG), ("YD CLOSED", "DD = T - 1", ORG), ("L7D RAISED", L7, ORG), ("L7D CLOSED", "DD BETWEEN T - 7 AND T", ORG),
       ("L30D RAISED", L30, ORG4), ("L30D CLOSED", "DD BETWEEN T - 30 AND T", ORG), ("L7D PENDING", L7 + " AND " + PEN, ORG),
       ("L30D PENDING", L30 + " AND " + PEN, ORG)]
TRD_ST = [("TTL ISSUE PENDING", PEN, ORG), ("ISSUE PENDING >30 DAYS", "CD < T - 30 AND " + PEN, ORG)]
TREND_LV = {
    # key: (name columns, GROUP BY, ORDER BY) - the side tables' own headings
    "TREND": (LEVELS["STORE"][0], None, LEVELS["STORE"][2]),
    "TREND_CL": ([("CLUSTER", "CL", 95), ("CM NAME", "CL_NM", 190)], "TER, ZN, CL, CL_NM", LEVELS["CLUSTER"][2]),
    "TREND_ZN": ([("REGION", "ZN", 80), ("RM NAME", "ZN_NM", 190)], "TER, ZN, ZN_NM", LEVELS["ZONE"][2]),
}


def _trend_layout(key):
    names = TREND_LV[key][0]
    lay = [(_c("S.NO.", cw=50, al="c", bg=BLU), None, None)]
    lay += [(_c(n, cw=w, bg=BLU, al="c" if w < 100 else None), x, None) for n, x, w in names]
    meas = TRD + (TRD_ST if key == "TREND" else [])
    for j, (n, x, bg) in enumerate(meas):
        kw = {"sep": YEL} if j == 0 else {}
        if "PENDING" in n:
            kw["rules"] = OVR
        lay.append((_c(n, "num", [TTLG], [BLU], bg=bg, cw=76, al="c", **kw), x, "SUM"))
    if key == "TREND":   # a largest value, not a count: TOTAL = the largest, never summed
        lay.append((_c("OLDEST ISSUE AGEING", "num", [TTLG], [BLU], bg=ORG, cw=80, al="c", nosum=True),
                    "MAX(IFF(%s, AG, NULL))" % PEN, "MAX"))
    _number([c for c, _x, _a in lay])
    return lay


def _trend_sql(key):
    lay = _trend_layout(key)
    names, grp, order = TREND_LV[key]
    meas = [(x, a) for _c2, x, a in lay if a]
    agg = ", ".join(("COUNT_IF(%s)" % x if a == "SUM" else x) + " AS V%d" % i for i, (x, a) in enumerate(meas))
    base = ("WITH i AS (%s), h AS (%s), a AS (SELECT ST, COUNT_IF(%s OR %s) AS OPN, %s FROM i GROUP BY ST),"
            " sm AS (SELECT h.*, %s FROM h LEFT JOIN a ON a.ST = h.ST WHERE h.ACT OR COALESCE(a.OPN, 0) > 0)"   # the stores of ST_ONE_LINER
            % (ISS, HIER, PEN, WIP, agg, ", ".join(("COALESCE(a.V%d, 0)" if a == "SUM" else "a.V%d") % i + " AS V%d" % i
                                         for i, (_x, a) in enumerate(meas))))
    if grp:
        rows = base + " SELECT %s, %s FROM sm GROUP BY %s" % (grp, ", ".join("SUM(V%d) AS V%d" % (i, i) for i in range(len(meas))), grp)
    else:
        rows = base + " SELECT * FROM sm"
    return _wrap(rows, order, [x for _n, x, _w in names] + ["V%d" % i for i in range(len(meas))],
                 [None] * len(names) + ["%s(V%d)" % (a, i) for i, (_x, a) in enumerate(meas)], "tr")


# ---------------------------------------------------------------- ZN-DPT WISE SUMMARY (department x PAN INDIA + zone)
ZONES = ["T1-Z1", "T1-Z2", "T1-Z3", "T1-Z4", "T1-Z5", "T1-Z6", "T2-Z7", "T2-Z8", "T2-Z9", "T2-Z10", "T2-Z11", "T2-Z12"]
ZBLK = [("TD RAISE", YD), ("PEND", PEN), ("WIP", WIP), ("DONE", MTD + " AND " + COM)]   # DONE = ST DEPT-WISE's MYD CLOSED


def _zd_layout():
    lay = [(_c("S.NO.", cw=50, al="c", bg=BLU), None), (_c("DEPT.", cw=190, bg=BLU), "CAT")]
    for z in ["PAN INDIA"] + ZONES:
        cond = "TRUE" if z == "PAN INDIA" else "ZN = '%s'" % z
        for j, (n, x) in enumerate(ZBLK):
            kw = {"sep": YEL} if j == 0 else {}
            if n == "PEND":
                kw["rules"] = OVR
            lay.append((_c(n, "num", [z], [BLU], bg=BLU, cw=58 if j else 66, al="c", **kw), "%s AND %s" % (cond, x)))
    _number([c for c, _x in lay])
    return lay


def _zd_sql():
    lay = _zd_layout()
    cnt = lay[2:]
    dord = "ARRAY_POSITION(CAT::VARIANT, ARRAY_CONSTRUCT(%s))" % ", ".join("'%s'" % d for d in DEPTS)
    rows = ("WITH i AS (%s), h AS (%s) SELECT i.CAT, %s FROM i JOIN h ON h.ST = i.ST WHERE i.CAT <> ''"
            " GROUP BY i.CAT" % (ISS, HIER, ", ".join("COUNT_IF(%s) AS V%d" % (x, k) for k, (_c2, x) in enumerate(cnt))))
    return _wrap(rows, "%s IS NULL, %s, CAT" % (dord, dord), ["CAT"] + ["V%d" % k for k in range(len(cnt))],
                 [None] + ["SUM(V%d)" % k for k in range(len(cnt))], "zd")


# ---------------------------------------------------------------- DETAILS (every issue, the Excel's columns)
def _det_spec():
    T = "text"
    q = lambda n: 'r."%s"' % n
    cols = [("Issue #", q("Issue #"), 80, "c"), ("STORECODE", "r.STORECODE", 80, "c"), ("Created At", q("Created At"), 95, "c"),
            ("Department", q("Department"), 140, None), ("Category", q("Category"), 150, None),
            ("ASSIGNEDTOEMAIL", q("CATEGORY EMAIL"), 190, None), ("Assigned To", q("CLAIMED BY NAME"), 150, None),
            ("Group", q("Group"), 120, None), ("ISSUESUBCATEGORY", "r.ISSUESUBCATEGORY", 160, None),
            ("ISSUETYPE", "r.ISSUETYPE", 130, None), ("Title", q("Title"), 200, None), ("Description", q("Description"), 260, None),
            ("BGTQTY", "r.BGTQTY", 70, "c"), ("Quotation 1", q("Quotation 1"), 90, None), ("Quotation 2", q("Quotation 2"), 90, None),
            ("WIPQTY", "r.WIPQTY", 70, "c"), ("TASKAGEING", "r.TASKAGEING", 80, "c"), ("ASSIGNEDBYNAME", "r.ASSIGNEDBYNAME", 150, None),
            ("ASSIGNEDBYEMAIL", "r.ASSIGNEDBYEMAIL", 190, None), ("ASSIGNEDBYECODE", "r.ASSIGNEDBYECODE", 90, "c"),
            ("CONTACTNO1", "r.CONTACTNO1", 100, "c"), ("CONTACTNO2", "r.CONTACTNO2", 100, "c"), ("ACTIONDATE", "r.ACTIONDATE", 95, "c"),
            ("Status", "UPPER(r.\"Status\")", 95, "c"), ("COMPLETEDDATE", "r.COMPLETEDDATE", 100, "c"), ("REMARKS", "r.REMARKS", 220, None),
            ("LATEST REMARK", q("Latest Remark"), 220, None), ("REMARK DATE", q("Remark Date"), 95, "c"),
            ("COMMENT DATE", q("Comment Date"), 95, "c"),
            ("MONTH", "UPPER(TO_VARCHAR(CONVERT_TIMEZONE('Asia/Kolkata', r.\"created_at\"), 'MON-YY'))", 70, "c"),
            ("ATTACHMENTS", q("Attachments"), 90, None), ("Quotation Files", q("Quotation Files"), 90, None),
            ("BARCODE", "r.BARCODE", 110, "c"), ("ARTICLE NUMBER", q("ARTICLE NUMBER"), 110, "c"),
            ("ARTICLE DESCRIPTION", q("ARTICLE DESCRIPTION"), 200, None), ("SEGMENT", "r.SEGMENT", 90, None),
            ("DIVISION", "r.DIVISION", 90, None), ("SUB DIVISION", q("SUB DIVISION"), 100, None),
            ("MAJ CATEGORY", q("MAJ CATEGORY"), 110, None), ("MC CODE", q("MC CODE"), 80, "c"),
            ("MC DESCRIPTION", q("MC DESCRIPTION"), 150, None), ("COLOR CODE", q("COLOR CODE"), 80, "c"), ("SIZE", "r.SIZE", 60, "c"),
            ("MRP", "r.MRP", 70, "c"), ("RANGE SEGMENT", q("RANGE SEGMENT"), 100, None),
            ("NATURE OF ARTICLE", q("NATURE OF ARTICLE"), 110, None), ("VENDOR", "r.VENDOR", 150, None),
            ("VENDOR DESIGN", q("VENDOR DESIGN"), 110, None), ("ARTICLE STATUS", q("ARTICLE STATUS"), 100, None),
            ("ARTICLE CATEGORY", q("ARTICLE CATEGORY"), 110, None)]
    st = [["eq", "PENDING", "bad"], ["eq", "IN PROGRESS", "warn"], ["eq", "COMPLETED", "good"]]
    out = [(_c("S.NO.", cw=55, al="c", bg=ORG), None)]
    for n, x, w, al in cols:
        fmt = "num" if n == "TASKAGEING" else T
        kw = {"rules": st} if n == "Status" else {}
        out.append((_c(n, fmt, bg=ORG, cw=w, al=al, **kw), x))
    return out


def _det_cols():
    return _number([c for c, _x in _det_spec()])


def _det_sql():
    exprs = [x for _c2, x in _det_spec()[1:]]
    sel = ", ".join("%s AS X%d" % (x, i) for i, x in enumerate(exprs))
    rows = "SELECT %s, r.\"created_at\" AS O1, r.\"issue_number\" AS O2 FROM V2RETAIL.KARMA.ISSUE_REPORT r" % sel
    return _wrap(rows, "O1 DESC, O2 DESC", ["X%d" % i for i in range(len(exprs))], None, "de")


# ---------------------------------------------------------------- the page
def _one(key, sheet, title, cols, rows, **kw):
    s = {"key": key, "sheet": sheet, "kind": "one", "title": title, "table": "", "depth": 2, "store_col": None, "rows": rows,
         "export": True, "columns": cols}
    s.update(kw)
    if "link_title" not in s:
        s["nolink"] = True
    return s


SPEC = {
    "source": "Karma issues (KARMA.ISSUE_REPORT) + store hierarchy (PULSE.V_ORG_STORE_HIERARCHY) via Snowflake, live",
    "loaded_at": "",
    "sheets": [
        _one("TER", "TERITORY WISE", "Zone wise (territory) issue details", _level_cols("TER"), 20),
        # the One liner: the Retail Support one-liner dashboard - ZONE WISE (TERITORY / ZONE filters, the cards) over ST_ONE_LINER
        _one("ZONE", "ZONE WISE", "Region wise (zone) issue details", _level_cols("ZONE"), 50,
             link_title=TAG + " - ONE LINER", link_q="detail=STORE&view=oneliner"),   # the library adds sheet=ZONE itself
        _one("CLUSTER", "CLUSTER WISE", "Cluster wise issue details", _level_cols("CLUSTER"), 200),
        _one("STORE", "ST_ONE_LINER", "Pan India issue tracker - store wise", _level_cols("STORE"), 3000),
        _one("DEPT", "ST DEPT-WISE", "Pan India issue tracker - store x department", [c for c, _x in _dept_layout()], 3000),
        _one("TREND", "TREND", "Issue trend - store wise", [c for c, _x, _a in _trend_layout("TREND")], 3000),
        _one("TREND_CL", "TREND - CLUSTER WISE", "Issue trend - cluster wise", [c for c, _x, _a in _trend_layout("TREND_CL")], 200),
        _one("TREND_ZN", "TREND - ZONE WISE", "Issue trend - zone wise", [c for c, _x, _a in _trend_layout("TREND_ZN")], 50),
        _one("ZNDPT", "ZN-DPT WISE SUMMARY", "Issue tracker - department x zone", [c for c, _x in _zd_layout()], 100),
        # DETAILS carries the library's Detailed link: the page on DETAILS with every tab. Over BIG rows: paged in Snowflake.
        {"key": "DETAILS", "sheet": "DETAILS", "kind": "detail", "link_title": TAG + " - DETAILED",
         "title": "Every Karma issue (the Excel's DETAILS columns)", "table": "", "depth": 1, "store_col": None,
         "rows": sopchk.BIG + 1, "export": True, "columns": _det_cols()},
    ],
}
# the cards of the One liner (ZONE WISE)
_TILES = {"PENDING": "PENDING", "WIP": "WIP", "ST_OVERAGED ISSUES >30 DAYS": "OVERAGED >30 DAYS", "COMPLETED": "COMPLETED",
          "COMP%": "COMP%", "YD RAISED": "YD RAISED", "YD CLOSED": "YD CLOSED", "MTD RAISED": "MTD RAISED"}
for _c3 in SPEC["sheets"][1]["columns"]:
    if _c3["name"] in _TILES and not _c3.get("omit"):
        _c3["tile"] = _TILES[_c3["name"]]


class PkPack(sopchk.Pack):
    """sopchk.Pack over live queries: report date = today (IST), loaded at = the latest issue in the Karma copy."""

    def _meta(self, uid, d=None):
        hit = sopchk.Pack._MEM.get(("meta", self.code, None))
        if hit and time.time() - hit[0] < sopchk.META_SECONDS:
            return hit[1]
        sql = ("select to_varchar(%s, 'DD-Mon-YYYY') TD, dayname(%s) DAY, to_varchar(convert_timezone('Asia/Kolkata', max(\"created_at\")),"
               " 'DD-Mon-YYYY HH24:MI') BUILT from V2RETAIL.KARMA.ISSUE_REPORT" % (TDY, TDY))
        names, raw = self._run("meta", sql, {}, [int(time.time() // sopchk.META_SECONDS)], 1, uid)
        r = dict(zip(names, raw[0])) if raw else {}
        out = ({"title": "%s — %s" % (self.tag, r.get("TD") or ""), "td": r.get("TD") or "", "day": r.get("DAY") or ""}, r.get("BUILT") or "")
        sopchk.Pack._MEM[("meta", self.code, None)] = (time.time(), out)
        return out

    def _src(self, s, d):
        k = s["key"]
        if k in LEVELS:
            return _level_sql(k)
        if k in TREND_LV:
            return _trend_sql(k)
        return {"DEPT": _dept_sql, "ZNDPT": _zd_sql, "DETAILS": _det_sql}[k]()


try:
    PKIT = PkPack("pkit", API, PAGE, SPEC, {"": "/ISSUE TRACKER"}, [], TAG, exclusive=True, tree="custom:retailsupport",
                  new_folders=True, owner="RETAIL_OPS")
    router = PKIT.router
except Exception:  # noqa: BLE001 - never stops the app
    import logging
    logging.getLogger("pulse").exception("PAN INDIA KARMA ISSUE TRACKER not loaded")
    PKIT, router = None, APIRouter()


def seed(cur):
    if PKIT:
        PKIT.seed(cur)
