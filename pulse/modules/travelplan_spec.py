"""ANNUAL TRAVEL EXPENSES PLAN.xlsx: one table / report per data sheet, with the sheet's own header names.

Shared by the Snowflake loader (load_travelplan.py) and the V2Pulse module (travelplan.py). Types: T text, N number, D date. HO SEAT WISE HIERARCHY is
one row per employee per month (85 employees x 13 months, Apr-26 to Apr-27); its totals row 4 is not loaded. D.O.B. and D-O-J- come in three
formats in the sheet (real dates, dd/mm/yyyy text, dd.mm.yyyy text); all become dates, and a "-" becomes blank. SUMMARY holds two all-zero rows."""
import re

PULSE = "V2RETAIL.PULSE"
SOURCE_FILE = "ANNUAL TRAVEL EXPENSES PLAN.xlsx"
# the sheet carries employee e-mail, mobile and date of birth: management and finance roles only (no HO staff, no regional / zonal roles)
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "FINANCE"]


def _ci(letters):
    n = 0
    for ch in letters.upper():
        n = n * 26 + ord(ch) - 64
    return n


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
    return [(p[0], _ci(p[1]) - 1, p[2] if len(p) > 2 else "T") for p in pairs]


TABLES = []


def add(key, sheet, code, title, desc, columns, start, filters, ncols, key_col=0, max_row=None):
    taken, names = ["ROW_NO", "SHEET_NAME"], []
    for display, idx, ty in columns:
        sn = snake(display, taken)
        taken.append(sn)
        names.append(sn)
    TABLES.append(dict(key=key, sheet=sheet, code=code, title=title, desc=desc, columns=columns, snakes=names, start=start, filters=filters,
                       ncols=ncols, month_date=None, key_col=key_col, max_row=max_row, table="RPT_TRVPLAN_" + key, view="V_BI_TRVPLAN_" + key))


add("HO", "HO SEAT WISE HIERARCHY", "travelplan-ho", "Annual travel plan — HO seat wise hierarchy",
    "The head-office employee master with the 7-day travel budget by month (Apr-26 to Apr-27): employee, reporting manager, hotel and fooding. Same as "
    "the HO SEAT WISE HIERARCHY sheet. Contains e-mail, contact numbers and dates of birth: management and finance roles only.",
    cols(("S.no", "A"), ("DEP.SNO.", "B"), ("Location / Region", "C"), ("Company", "D"), ("REGION/ZONE", "E"), ("CL", "F"), ("Emp Code", "G"),
         ("Name of Employee", "H"), ("E MAIL ID", "I"), ("CONTACT NO", "J"), ("Gender", "K"), ("D.O.B.", "L", "D"), ("D-O-J-", "M", "D"),
         ("Department", "N"), ("Designation", "O"), ("AGEING", "P", "N"), ("Reporting MANAGER DESG", "Q"), ("REPORTING MANAGER EMP CD", "R"),
         ("REPORTING MANAGER NM", "S"), ("REPORTING MANAGER MAIL ID", "T"), ("REPORTING MANAGER CONTACT NO", "U"), ("MONTH", "V", "D"),
         ("EXPENSES 7 DAYS BGT AMT", "W", "N"), ("DAY HOTEL", "X", "N"), ("DAY FOODING", "Y", "N"), ("HOTEL", "Z", "N"), ("FOODING", "AA", "N")),
    6, [("Location / Region", "select"), ("Company", "select"), ("REGION/ZONE", "select"), ("CL", "select"), ("Emp Code", "contains"),
        ("Name of Employee", "contains"), ("Gender", "select"), ("Department", "select"), ("Designation", "select"),
        ("Reporting MANAGER DESG", "select"), ("REPORTING MANAGER NM", "select"), ("MONTH", "date")], 28)

add("SUMMARY", "SUMMARY", "travelplan-summary", "Annual travel plan — Summary",
    "The SUMMARY REPORT DETAILS sheet: head count by department and source (external, internal promotion, zonal / regional / cluster manager). The "
    "sheet holds two all-zero rows.",
    cols(("Department", "A"), ("TTL", "B", "N"), ("EXTERNAL", "C", "N"), ("INTERNAL PROMOTION", "D", "N"), ("ZONAL MANAGER", "E", "N"),
         ("ZM ASST", "F", "N"), ("REGIONAL MANAGER", "G", "N"), ("CLUSTER MANAGER", "H", "N")),
    4, [], 8, key_col=1, max_row=40)

BY_KEY = {t["key"]: t for t in TABLES}
