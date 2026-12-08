"""EMPLOYEE COST ABP PLAN-FY 26-27.-FINAL VETTED.xlsx: one table / report per data sheet, with the sheet's own header names.

Shared by the Snowflake loader (load_mancost.py) and the V2Pulse module (mancost.py). Same design as rentplan_spec.py. Types: T text, N number, D date.
Repeated headers get a numbered suffix (STATS (2), GAP (2), REMARKS (2)); the #REF! helper column on the roll-up sheets is left out; the unlabelled
key column on the plan sheet is KEY. Header line breaks become spaces. The source sheet names have typos / trailing spaces; they are looked up
exactly as written and stored trimmed. The plan sheet also carries MONTH_DATE (APR-26 -> 2026-04-01) so months sort in time order."""
import re

PULSE = "V2RETAIL.PULSE"
SOURCE_FILE = "EMPLOYEE COST ABP PLAN-FY 26-27.-FINAL VETTED.xlsx"
HO = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "FINANCE", "ZONAL_HEAD", "REGIONAL_HEAD"]
MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


def _ci(letters):
    n = 0
    for ch in letters.upper():
        n = n * 26 + ord(ch) - 64
    return n


def _letters(k):
    out = ""
    while k:
        k, r = divmod(k - 1, 26)
        out = chr(65 + r) + out
    return out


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


def add(key, sheet, code, title, desc, columns, start, filters, ncols, month_date=None):
    taken, names = ["ROW_NO", "SHEET_NAME", "MONTH_DATE"], []
    for display, idx, ty in columns:
        sn = snake(display, taken)
        taken.append(sn)
        names.append(sn)
    TABLES.append(dict(key=key, sheet=sheet, code=code, title=title, desc=desc, columns=columns, snakes=names, start=start, filters=filters,
                       ncols=ncols, month_date=month_date, table="RPT_MANCOST_" + key, view="V_BI_MANCOST_" + key))


def _fig(first_letter, names):
    base = _ci(first_letter)
    return cols(*[(n, _letters(base + i), t) for i, (n, t) in enumerate(names)])


_BGT = [("FINANCE BGT-FY-2026-27", "N"), ("RETAIL BGT-FY-2026-27", "N"), ("GAP", "N"), ("REASON", "T"), ("REMARKS", "T")]
_ACT = [("FINANCE ACT YTLM", "N"), ("RETAIL ACT YTLM", "N"), ("LM", "N"), ("ACT FY-2025-26", "N"), ("YTLM VAL", "N"), ("YTLM AVG", "N"),
        ("BGT PSF", "N"), ("LYSM PSF", "N"), ("YTLM PSF", "N")]
_OLD = [("OLD ST_FY 25-26", "N"), ("OLDST_ FY-26-27", "N"), ("ANNUAL SSG G/DG", "N"), ("ANNUAL CO G/DG", "N")]
_PCT = [("% TO  SALES FY-26-27", "N"), ("% TO  SALES FY-25-26", "N"), ("LYSP GW%", "N")]
_ROLL = _BGT + _ACT + _OLD + _PCT   # 21 figures after the two sale-plan columns (cluster / region / zone)

add("PLAN", "EMPOYEE COST ABP PLAN", "mancost-plan", "Annual manpower cost — Employee cost ABP plan",
    "The FY-26-27 employee cost plan by store and month: sale plan and last year's sale, finance and retail budgets, the gap and its reason, "
    "actuals to last month, PSF and employee cost as a % of sales. Same as the EMPOYEE COST ABP PLAN sheet (the unlabelled key column is KEY).",
    cols(("ZONE", "A"), ("REG", "B"), ("CLS", "C"), ("LOC-CD", "D"), ("LOC-NM", "E"), ("AREA", "F", "N"), ("ST_TYP", "G"), ("OLD NEW UPC", "H"),
         ("YEAR", "I"), ("QTR", "J"), ("MONTH", "K"), ("working", "L", "N"), ("GROUP-GL", "M"), ("PNL-HEAD", "N"), ("STATS", "O"),
         ("STATS (2)", "P"), ("OP-DT", "Q", "D"), ("KEY", "R"))
    + _fig("S", [("SALE PLAN FY-26-27", "N"), ("SALE ACT FY-25-26", "N")] + _BGT)
    + _fig("Z", [("FINANCE ACT YTLM", "N"), ("RETAIL ACT YTLM", "N"), ("LM", "N"), ("ACT FY-2025-26", "N"), ("YTLM VAL TILL AUG", "N"),
                 ("YTLM AVG TILL AUG", "N"), ("BGT PSF FY-2026-27", "N"), ("ACT FY-2025-26 PSF", "N"), ("YTLM PSF TILL AUG-2026", "N"),
                 ("ANNUAL SSG G/DG", "N"), ("ANNUAL CO G/DG", "N"), ("% TO  SALES FY-26-27", "N"), ("% TO  SALES FY-25-26", "N"),
                 ("GAP (2)", "N"), ("REMARKS (2)", "T")]),
    7, [("ZONE", "select"), ("REG", "select"), ("CLS", "select"), ("LOC-CD", "contains"), ("LOC-NM", "contains"), ("ST_TYP", "select"),
        ("OLD NEW UPC", "select"), ("YEAR", "select"), ("QTR", "select"), ("MONTH", "select"), ("GROUP-GL", "select"),
        ("PNL-HEAD", "select"), ("STATS", "select"), ("REASON", "select"), ("OP-DT", "date")], 40, month_date="MONTH")

add("ONELINER", "ST_ONE LINER", "mancost-oneliner", "Annual manpower cost — Store one liner",
    "One line per store and GL: sale plan and last year's sale, finance and retail budgets, the gap and its reason, actuals to last month, PSF, "
    "growth and employee cost as a % of sales. Same as the ST_ONE LINER sheet (the #REF! column is left out).",
    cols(("ZONE", "A"), ("REG", "B"), ("CLS", "C"), ("LOC-CD", "D"), ("LOC-NM", "E"), ("AREA", "F", "N"), ("ST_TYP", "G"), ("OLD NEW UPC", "H"),
         ("GROUP-GL", "I"), ("PNL-HEAD", "J"), ("STATS", "K"), ("STATS (2)", "L"), ("OP-DT", "M", "D"))
    + _fig("O", [("SALE PLAN FY-26-27", "N"), ("SALE PLAN FY-25-26", "N")] + _BGT + _ACT[:9] + _OLD + _PCT),
    7, [("ZONE", "select"), ("REG", "select"), ("CLS", "select"), ("LOC-CD", "contains"), ("LOC-NM", "contains"), ("ST_TYP", "select"),
        ("OLD NEW UPC", "select"), ("GROUP-GL", "select"), ("PNL-HEAD", "select"), ("STATS", "select"), ("REASON", "select"),
        ("OP-DT", "date")], 37)

add("CLUSTER", "CL WISE", "mancost-cluster", "Annual manpower cost — Cluster wise",
    "Per cluster and GL: sale plan and last year's sale, budgets, the gap and its reason, actuals, PSF, growth and employee cost as a % of sales. "
    "Same as the CL WISE sheet (the #REF! column is left out).",
    cols(("ZONE", "A"), ("REG", "B"), ("CLS", "C"), ("ST_TYP", "D"), ("GROUP-GL", "E"), ("PNL-HEAD", "F"), ("STATS", "G"), ("STATS (2)", "H"),
         ("OP-DT", "I", "D"))
    + _fig("K", [("SALE PLAN FY-26-27", "N"), ("SALE PLAN FY-25-26", "N")] + _ROLL),
    7, [("ZONE", "select"), ("REG", "select"), ("CLS", "select"), ("ST_TYP", "select"), ("GROUP-GL", "select"), ("PNL-HEAD", "select"),
        ("STATS", "select"), ("REASON", "select")], 33)

add("REGION", "REG WISE ", "mancost-region", "Annual manpower cost — Region wise",
    "Per region and GL: sale plan and last year's sale, budgets, the gap, actuals, PSF, growth and employee cost as a % of sales. Same as the "
    "REG WISE sheet (the #REF! column is left out).",
    cols(("ZONE", "A"), ("REG", "B"), ("GROUP-GL", "C"), ("PNL-HEAD", "D"), ("STATS", "E"), ("STATS (2)", "F"), ("OP-DT", "G", "D"))
    + _fig("I", [("SALE PLAN FY-26-27", "N"), ("SALE PLAN FY-25-26", "N")] + _ROLL),
    7, [("ZONE", "select"), ("REG", "select"), ("GROUP-GL", "select"), ("PNL-HEAD", "select"), ("STATS", "select")], 31)

add("ZONE", "ZONE WISE ", "mancost-zone", "Annual manpower cost — Zone wise",
    "Per zone and GL: sale plan and last year's sale, budgets, the gap, actuals, PSF, growth and employee cost as a % of sales, with the zone "
    "manager and project assignee. Same as the ZONE WISE sheet (the #REF! column is left out).",
    cols(("ZONE", "A"), ("ZM NAME", "B"), ("GROUP-GL", "C"), ("PNL-HEAD", "D"), ("STATS", "E"), ("STATS (2)", "F"), ("OP-DT", "G", "D"))
    + _fig("I", [("SALE PLAN FY-26-27", "N"), ("SALE PLAN FY-25-26", "N")] + _ROLL) + cols(("PROJECT ASSIGN", "AF")),
    7, [("ZONE", "select"), ("ZM NAME", "select"), ("GROUP-GL", "select"), ("PNL-HEAD", "select"), ("STATS", "select"),
        ("PROJECT ASSIGN", "select")], 32)

BY_KEY = {t["key"]: t for t in TABLES}
