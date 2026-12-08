"""One specification of RETAIL_NAVIGATION SHEET-FINAL-OCT-2026.xlsx, shared by the Snowflake loader (load_navsheet.py) and the V2Pulse
module (navsheet.py), so the report columns are the Excel's own header names and the filters match the data.

Every data sheet becomes one table / report with the sheet's column headers. The 12 hidden department sheets (INVENTORY, HR, ...) share
one layout and are one report with a SHEET column. Columns whose header cell is empty in the workbook but that hold data (report number,
report name, frequency) get the name used on the sibling sheets; those are marked inferred in the description. Empty sheets
(0001, 0002, REFURBISHMENT TRACKER) are skipped."""
import re


def _ci(letters):
    """Column letters -> 1-based index (no openpyxl needed on the server)."""
    n = 0
    for ch in letters.upper():
        n = n * 26 + ord(ch) - 64
    return n

PULSE = "V2RETAIL.PULSE"
SOURCE_FILE = "RETAIL_NAVIGATION SHEET-FINAL-OCT-2026.xlsx"
HO = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF"]
PEOPLE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "HR", "DEPT_MIS_OWNER"]


def snake(name, taken=()):
    s = re.sub(r"[^A-Z0-9]+", "_", name.upper()).strip("_") or "COL"
    if s[0].isdigit():
        s = "C_" + s
    base, n = s, 2
    while s in taken:
        s = "%s_%d" % (base, n)
        n += 1
    return s


def cols(*pairs):
    """('DISPLAY NAME', 'COLLETTER'[, 'D']) -> [(display, zero-based index, type)]."""
    return [(p[0], _ci(p[1]) - 1, p[2] if len(p) > 2 else "T") for p in pairs]


_GAPFLAGS = (("ONE LINER-RPT",), ("ONE LINER -GAP REPORT",), ("REPORT",), ("GAP REPORT",))
TABLES = []


def add(key, sheets, code, title, desc, columns, start, filters, audience=HO, key_col=0, sheet_col=False, overrides=None):
    """filters: [(display column, 'select' | 'contains' | 'date')]. Tables are GOLD.RPT_NAVSHEET_<key>, views PULSE.V_BI_NAVSHEET_<key>."""
    taken = ["ROW_NO", "SHEET_NAME"]
    names = []
    for display, idx, ty in columns:
        sn = snake(display, taken)
        taken.append(sn)
        names.append(sn)
    TABLES.append(dict(key=key, sheets=sheets, code=code, title=title, desc=desc, columns=columns, snakes=names, start=start,
                       filters=filters, audience=audience, key_col=key_col, sheet_col=sheet_col, overrides=overrides or {},
                       table="RPT_NAVSHEET_" + key, view="V_BI_NAVSHEET_" + key))


# ---- navigation and function sheets ------------------------------------------------------------------------------------------
add("NAVIGATION", ["NAVIGATION-FINAL"], "navsheet-navigation", "Navigation sheet — 10 commandments",
    "The commandments navigation: department, commandment, owner, co-owner and super owner, with the report flags and the path. "
    "Same as the NAVIGATION-FINAL sheet.",
    cols(("S.NO.", "A"), ("DEPT.", "B"), ("COMMANDMENTS", "C"), ("HL", "D"), ("OWNER", "E"), ("CO-OWNER", "F"), ("SUPER OWNER", "G"),
         ("ONE LINER-RPT", "H"), ("ONE LINER -GAP REPORT", "I"), ("REPORT", "J"), ("GAP REPORT", "K"), ("PATH ADDRESS", "L")), 5,
    [("DEPT.", "select"), ("COMMANDMENTS", "select"), ("OWNER", "select"), ("CO-OWNER", "select"), ("SUPER OWNER", "select")])
add("ABP", ["ABP"], "navsheet-abp", "Navigation — ABP function wise",
    "ABP (annual business plan) functions: department, commandment, sub-department, micro function and owners. Same as the ABP sheet.",
    cols(("S.NO.", "A"), ("DEPT.", "B"), ("COMMANDMENT", "C"), ("SUB DEPT.", "D"), ("MICRO FUNCTION", "E"), ("HL", "F"), ("OWNER", "H"),
         ("CO-OWNER", "I"), ("SUPER OWNER", "J"), ("ONE LINER-RPT", "K"), ("ONE LINER -GAP REPORT", "L"), ("REPORT", "M"),
         ("GAP REPORT", "N")), 5,
    [("DEPT.", "select"), ("COMMANDMENT", "select"), ("SUB DEPT.", "select"), ("MICRO FUNCTION", "contains"), ("OWNER", "select"),
     ("CO-OWNER", "select"), ("SUPER OWNER", "select")])
add("MASTERS", ["MASTERS"], "navsheet-masters", "Navigation — Masters function wise",
    "Masters functions: department, commandment, sub-department, F no., micro function and owners. Same as the MASTERS sheet.",
    cols(("S.NO.", "A"), ("DEPT.", "B"), ("COMMANDMENT", "C"), ("SUB DEPT.", "D"), ("F NO.", "E"), ("MICRO FUNCTION", "F"), ("HL", "G"),
         ("OWNER", "I"), ("CO-OWNER", "J"), ("SUPER OWNER", "K"), ("REMARKS", "L")), 5,
    [("DEPT.", "select"), ("SUB DEPT.", "select"), ("MICRO FUNCTION", "contains"), ("OWNER", "select"), ("CO-OWNER", "select"),
     ("SUPER OWNER", "select")])
add("TCODE", ["T-CODE"], "navsheet-tcode", "Navigation — T-Code function wise",
    "T-code functions: sub-department (the T-code), micro function, owners, frequency, report status, the tool before and after, and the "
    "automation date. Same as the T-CODE sheet.",
    cols(("S.NO.", "A"), ("DEPT.", "B"), ("ATTRIBUTE", "C"), ("SUB DEPT.", "D"), ("MICRO FUNCTION", "E"), ("HL", "F"), ("OWNER", "G"),
         ("CO-OWNER", "H"), ("SUPER OWNER", "I"), ("FRQ", "K"), ("REPORT STATUS", "L"), ("T-CODE - BEFORE", "M"), ("T-CODE - AFTER", "N"),
         ("AUTOMATION DATE", "O", "D"), ("REMARKS", "P")), 5,
    [("SUB DEPT.", "select"), ("MICRO FUNCTION", "contains"), ("OWNER", "select"), ("CO-OWNER", "select"), ("SUPER OWNER", "select"),
     ("FRQ", "select"), ("REPORT STATUS", "select"), ("T-CODE - BEFORE", "select"), ("T-CODE - AFTER", "select"),
     ("AUTOMATION DATE", "date")])
add("MAKERCHECKER", ["MAKERCHECKER"], "navsheet-makerchecker", "Navigation — Maker/Checker function wise",
    "Maker/checker functions: sub-department, micro function, release date, owners, the report number and name, frequency and the report "
    "flags. Same as the MAKERCHECKER sheet (RPT NO., REPORT NAME and FRQ have no header in the sheet and are named as on GAP RPT).",
    cols(("S.NO.", "A"), ("DEPT.", "B"), ("ATTRIBUTE", "C"), ("SUB DEPT.", "D"), ("MICRO FUNCTION", "E"), ("HL", "F"),
         ("RELEASE DATE", "G", "D"), ("OWNER", "H"), ("CO-OWNER", "I"), ("SUPER OWNER", "J"), ("RPT NO.", "K"), ("REPORT NAME", "L"),
         ("FRQ", "N"), ("ONE LINER-RPT", "P"), ("ONE LINER -GAP REPORT", "Q"), ("REPORT", "R"), ("GAP REPORT", "S")), 5,
    [("SUB DEPT.", "select"), ("MICRO FUNCTION", "contains"), ("OWNER", "select"), ("CO-OWNER", "select"), ("SUPER OWNER", "select"),
     ("RPT NO.", "select"), ("FRQ", "select"), ("RELEASE DATE", "date")],
    key_col=1)   # S.NO. holds #REF! errors from row 119 on in the workbook, so a row is a data row when DEPT. is filled
add("REPORTS", ["REPORTS"], "navsheet-reports", "Navigation — Reports function wise",
    "Reports: sub-department (report group), micro function and owners. Same as the REPORTS sheet.",
    cols(("S.NO.", "A"), ("DEPT.", "B"), ("ATTRIBUTE", "C"), ("SUB DEPT.", "D"), ("MICRO FUNCTION", "E"), ("HL", "F"), ("OWNER", "G"),
         ("CO-OWNER", "H"), ("SUPER OWNER", "I")), 5,
    [("SUB DEPT.", "select"), ("MICRO FUNCTION", "contains"), ("OWNER", "select"), ("CO-OWNER", "select"), ("SUPER OWNER", "select")])
add("GAPRPT", ["GAP RPT"], "navsheet-gaprpt", "Navigation — Gap reports function wise",
    "Gap reports: sub-department, micro function, release date, owners, the report number and name, frequency and the report flags. "
    "Same as the GAP RPT sheet (the report code, REPORT NAME and FRQ have no header in the sheet).",
    cols(("S.NO.", "A"), ("DEPT.", "B"), ("ATTRIBUTE", "C"), ("SUB DEPT.", "D"), ("RPT NO.", "E"), ("MICRO FUNCTION", "F"), ("HL", "G"),
         ("RELEASE DATE", "H", "D"), ("OWNER", "I"), ("CO-OWNER", "J"), ("SUPER OWNER", "K"), ("RPT CODE", "L"), ("REPORT NAME", "M"),
         ("FRQ", "O"), ("ONE LINER-RPT", "R"), ("ONE LINER -GAP REPORT", "S"), ("REPORT", "T"), ("GAP REPORT", "U")), 5,
    [("ATTRIBUTE", "select"), ("SUB DEPT.", "select"), ("MICRO FUNCTION", "contains"), ("OWNER", "select"), ("CO-OWNER", "select"),
     ("SUPER OWNER", "select"), ("RPT CODE", "select"), ("FRQ", "select"), ("RELEASE DATE", "date")])

_DEPT_SHEETS = ["INVENTORY", "HR", "RETAIL PLANNING", "ADMIN ", "AUDIT", "FINANCE", "SCM", "IT", "RETAIL", "MRKT", "B&M", "INCUBATION"]
add("DEPT", _DEPT_SHEETS, "navsheet-departments", "Navigation — Department sheets",
    "The department gap-report sheets in one list (Inventory, HR, Retail planning, Admin, Audit, Finance, SCM, IT, Retail, Marketing, B&M, "
    "Incubation): pick a sheet to see it. Same columns as those sheets (RPT NO., REPORT NAME and FRQ have no header in the sheets).",
    cols(("S.NO.", "A"), ("DEPT.", "B"), ("ATTRIBUTE", "C"), ("SUB DEPT.", "D"), ("MICRO FUNCTION", "E"), ("HL", "F"),
         ("RELEASE DATE", "G", "D"), ("OWNER", "H"), ("CO-OWNER", "I"), ("SUPER OWNER", "J"), ("RPT NO.", "K"), ("REPORT NAME", "L"),
         ("FRQ", "M")), 4,
    [("SHEET", "select"), ("SUB DEPT.", "select"), ("MICRO FUNCTION", "contains"), ("OWNER", "select"), ("CO-OWNER", "select"),
     ("SUPER OWNER", "select"), ("RPT NO.", "select"), ("FRQ", "select"), ("RELEASE DATE", "date")],
    sheet_col=True,
    overrides={"INCUBATION": cols(("S.NO.", "A"), ("DEPT.", "B"), ("ATTRIBUTE", "C"), ("SUB DEPT.", "D"), ("MICRO FUNCTION", "E"),
                                  ("HL", "F"), ("OWNER", "G"), ("CO-OWNER", "H"), ("SUPER OWNER", "I"))})

# ---- yes/no KRA plan ---------------------------------------------------------------------------------------------------------
_YN = (("S.NO", "A"), ("DEPARTMENT", "B"), ("SUB DEPARTMENT", "C"), ("DESIGNATION", "D"), ("NAME", "E"), ("FREQ", "F"), ("MONTH", "G"),
       ("DATE", "H", "D"), ("DAY", "I"), ("TYPE", "J"))
_YN_F = [("DEPARTMENT", "select"), ("SUB DEPARTMENT", "select"), ("DESIGNATION", "select"), ("NAME", "select"), ("FREQ", "select"),
         ("MONTH", "select"), ("DAY", "select"), ("TYPE", "select"), ("DATE", "date")]
add("YES_NO", ["YES-NO"], "navsheet-yesno", "Yes/No KRA budget plan — designation wise",
    "The yes/no KRA budget plan: who plans which KRA subject on which date (execution or review). Same as the YES-NO sheet.",
    cols(*_YN, ("KRA BGT PLAN SUBJECT", "K"), ("DUPLICATE", "L"), ("REMARKS", "M")), 6, _YN_F + [("KRA BGT PLAN SUBJECT", "contains")],
    audience=PEOPLE)
add("YES_NO_OLD", ["YES-NO-OLD"], "navsheet-yesno-old", "Yes/No KRA budget plan — previous version",
    "The previous version of the yes/no KRA plan (the YES-NO-OLD sheet, hidden in the workbook): same layout with the KPI and KRA columns.",
    cols(*_YN, ("KPI", "K"), ("KRA", "L"), ("REMARKS", "M")), 6, _YN_F + [("KPI", "contains"), ("KRA", "contains")], audience=PEOPLE)

# ---- project tracker (two header rows flattened to "GROUP - SUB") --------------------------------------------------------------
_PG = [("S. NO", "A"), ("TYPE SAP/NON-SAP", "B"), ("PRIO RITY", "C"), ("PRIORITY LEVEL", "D"), ("PROJ/ TASK/SOP", "E"),
       ("PROJECT NAME", "F"), ("PROJECT NAME (2)", "G"), ("PROJ CURR. STATUS", "H"), ("OVER AGING DAYS", "I"),
       ("PROJECT MICRO POINTS", "K"), ("PAST STATUS", "M"), ("PROJ STATUS", "N"), ("PROJ AGEING DAYS", "O"),
       ("OVER AGEING DAYS", "P"), ("OVER AGEING STATUS", "Q"), ("ASSIGNED BY - DATE", "S", "D"), ("ASSIGNED BY - DEPT", "T"),
       ("ASSIGNED BY - NAME", "U"), ("BUSINESS OWNER", "V"), ("PROJ MANAGER", "W"), ("BRD - DRAFT", "Y"), ("BRD - AI", "Z"),
       ("BRD - FINAL", "AA"), ("BRD - BRD OWNER", "AB"), ("BRD - SIGN OFF BY", "AC"), ("BRD - SIGN OFF DATE", "AD", "D"),
       ("BRD - SIGN OFF BY MGT", "AE"), ("BRD - CURR. STATUS", "AF"), ("FUN-DOC - FINAL", "AH"), ("FUN-DOC - OWNER", "AI"),
       ("FUN-DOC - SIGN OFF BY", "AJ"), ("FUN-DOC - SIGN OFF DATE", "AK", "D"), ("FUN-DOC - SIGN OFF DATE (2)", "AL", "D"),
       ("FUN-DOC - CURR. STATUS", "AM"), ("TECH DOC", "AO"), ("DEVELOPMENT - FUNC-1", "AP"), ("DEVELOPMENT - FUNC-2", "AQ"),
       ("DEVELOPMENT - ABAPER-1", "AR"), ("DEVELOPMENT - ABAPER-2", "AS"), ("DEVELOPMENT - ABAPER-3", "AT"),
       ("DEVELOPMENT - CURR. STATUS", "AU"), ("TESTING - NAME", "AW"), ("TESTING - H.O DATE", "AX", "D"),
       ("TESTING - DONE DATE", "AY", "D"), ("GO LIVE - NAME", "BA"), ("GO LIVE - DATE", "BB", "D"), ("BGT DATE - ST", "BD", "D"),
       ("BGT DATE - CL", "BE", "D"), ("BGT DATE - TAT", "BF"), ("ACT DATE - ST", "BG", "D"), ("ACT DATE - CL", "BH", "D"),
       ("ACT DATE - TAT", "BI"), ("TAT DIFF", "BJ"), ("PROJ AGEING", "BK"), ("REMARKS", "BL"), ("MTH", "BM"), ("WEEK", "BN")]
add("PROJECT", ["PROJECT"], "navsheet-project", "Project tracker — V2 Retail CO transformation",
    "The transformation project tracker: type, priority, project, status, ageing, assigned by, business owner, project manager, and the BRD, "
    "functional doc, tech doc, development, testing, go-live and budget / actual dates. Same as the PROJECT sheet (grouped headers are "
    "shown as GROUP - SUB).",
    cols(*_PG), 7,
    [("TYPE SAP/NON-SAP", "select"), ("PRIO RITY", "select"), ("PRIORITY LEVEL", "select"), ("PROJ/ TASK/SOP", "select"),
     ("PROJECT NAME", "contains"), ("PROJ CURR. STATUS", "select"), ("PROJ STATUS", "select"), ("ASSIGNED BY - NAME", "select"),
     ("BUSINESS OWNER", "select"), ("PROJ MANAGER", "select"), ("DEVELOPMENT - FUNC-1", "select"), ("MTH", "select"),
     ("ASSIGNED BY - DATE", "date")])

# ---- ops dashboard / store navigation ----------------------------------------------------------------------------------------
add("ZM_OPS", ["ZM OPS DASHBOARD"], "navsheet-zm-ops", "Ops dashboard navigation — Zone wise",
    "Zone wise: zone, zonal head, the dashboard proof and the RM function maker-checker path. Same as the ZM OPS DASHBOARD sheet.",
    cols(("ZONE", "A"), ("ZONAL HEAD", "B"), ("DASHBOARD PROOF", "D"), ("HL", "E"), ("RM FUNC MAKER-CHECKER - PATH", "G")), 6,
    [("ZONE", "select"), ("ZONAL HEAD", "select")])
add("RM_OPS", ["RM OPS DASHBOARD"], "navsheet-rm-ops", "Ops dashboard navigation — Region wise",
    "Region wise: region, RM, zone, ZM and the dashboard proof. Same as the RM OPS DASHBOARD sheet.",
    cols(("REGION", "A"), ("RM", "B"), ("ZONE", "C"), ("ZM", "D"), ("DASHBOARD PROOF", "E"), ("HL", "F")), 6,
    [("REGION", "select"), ("RM", "select"), ("ZONE", "select"), ("ZM", "select")])
add("CM_OPS", ["CM OPS DASHBOARD"], "navsheet-cm-ops", "Ops dashboard navigation — Cluster wise",
    "Cluster wise: cluster, CM, region, RM and the dashboard proof. Same as the CM OPS DASHBOARD sheet (the three unnamed columns H, I and J "
    "are kept as PATH (H), NAME (I) and CLUSTER (J)).",
    cols(("CLUSTER", "A"), ("CM", "B"), ("REGION", "C"), ("RM", "D"), ("DASHBOARD PROOF", "E"), ("HL", "F"), ("PATH (H)", "H"),
         ("NAME (I)", "I"), ("CLUSTER (J)", "J")), 6,
    [("CLUSTER", "select"), ("CM", "select"), ("REGION", "select"), ("RM", "select")])
add("STORE_DASH", ["STORE DASHBOARD NAVIGATION"], "navsheet-store-dash", "Ops dashboard navigation — Store wise",
    "Store wise: store, cluster, CM, RM, region, zone, zonal head and the proof. Same as the STORE DASHBOARD NAVIGATION sheet "
    "(column I, the proof path, has no header in the sheet).",
    cols(("ST CD", "A"), ("ST NM", "B"), ("CLUSTER", "C"), ("CM NAME", "D"), ("RM", "E"), ("REGION", "F"), ("ZONE", "G"),
         ("ZONAL HEAD", "H"), ("PROOF PATH", "I"), ("PROOF", "J")), 3,
    [("ZONE", "select"), ("REGION", "select"), ("CLUSTER", "select"), ("CM NAME", "select"), ("RM", "select"), ("ZONAL HEAD", "select"),
     ("ST CD", "contains"), ("ST NM", "contains")])
add("STORE_NAV", ["STORE NAVIGATION "], "navsheet-store-nav", "Store navigation — maker checker",
    "Store maker-checker navigation: RM, region, zone, zonal head, cluster, CM, store and the dashboard link. Same as the STORE NAVIGATION "
    "sheet (the path in column L has no header in the sheet).",
    cols(("RM", "A"), ("REGION", "B"), ("ZONE", "C"), ("ZONAL HEAD", "D"), ("CLUSTER", "E"), ("CM NAME", "F"), ("ST CD", "G"),
         ("ST NM", "H"), ("DASHBOOARD HL", "J"), ("PATH", "L")), 5,
    [("ZONE", "select"), ("REGION", "select"), ("CLUSTER", "select"), ("CM NAME", "select"), ("RM", "select"), ("ZONAL HEAD", "select"),
     ("ST CD", "contains"), ("ST NM", "contains")])

BY_KEY = {t["key"]: t for t in TABLES}

# ---- unified catalog for the dashboard (the function sheets, one row per function) --------------------------------------------------
CATALOG_COLUMNS = ["SHEET", "DEPT", "ATTRIBUTE", "SUB_DEPT", "MICRO_FUNCTION", "OWNER", "CO_OWNER", "SUPER_OWNER", "FRQ", "RELEASE_DATE",
                   "REPORT_STATUS"]
# unified column -> display header in each source table (missing = blank)
CATALOG_SOURCES = {
    "ABP": {"ATTRIBUTE": "COMMANDMENT"}, "MASTERS": {"ATTRIBUTE": "COMMANDMENT"}, "TCODE": {}, "MAKERCHECKER": {}, "REPORTS": {},
    "GAPRPT": {}, "DEPT": {},
}
