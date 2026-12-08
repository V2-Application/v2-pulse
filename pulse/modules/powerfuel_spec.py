"""POWER AND FUEL ABP PLAN FY-26-27-FINAL VETTED.xlsx: one table / report per data sheet, with the sheet's own header names.

Shared by the Snowflake loader (load_powerfuel.py) and the V2Pulse module (powerfuel.py). Same design as mancost_spec.py. Types: T text, N number,
D date. Repeated headers get a numbered suffix (STATS (2)); the #REF! / #N/A helper column on the roll-up sheets is left out; the unlabelled key
column on the plan sheet is KEY. Header line breaks become spaces. The plan sheet also carries MONTH_DATE (APR-26 -> 2026-04-01)."""
import re

PULSE = "V2RETAIL.PULSE"
SOURCE_FILE = "POWER AND FUEL ABP PLAN FY-26-27-FINAL VETTED.xlsx"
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
                       ncols=ncols, month_date=month_date, table="RPT_POWFUEL_" + key, view="V_BI_POWFUEL_" + key))


def _fig(first_letter, names):
    base = _ci(first_letter)
    return cols(*[(n, _letters(base + i), t) for i, (n, t) in enumerate(names)])


_SALE = [("SALE FY-26-27 PLAN", "N"), ("SALE FY-25-26 PLAN", "N")]
_ACT = [("FINANCE ACT YTLM", "N"), ("RETAIL ACT YTLM", "N"), ("LM", "N"), ("ACT FY-2025-26", "N"), ("YTLM VAL", "N"), ("YTLM AVG", "N"),
        ("BGT PSF", "N"), ("LYSM PSF", "N"), ("YTLM PSF", "N")]
_PCT = [("% TO  SALES FY 26-27", "N"), ("% TO  SALES FY 25-26", "N"), ("LYSP GW%", "N")]
_OLD = [("OLD ST_FY 25-26", "N"), ("OLDST_ FY-26-27", "N"), ("ANNUAL SSG G/DG", "N"), ("ANNUAL CO G/DG", "N")]
_BGT = [("FINANCE BGT-FY-2026-27", "N"), ("RETAIL BGT-FY-2026-27", "N")]
_ROLL = [("GAP", "N"), ("REASON", "T"), ("REMARKS", "T")]   # roll-up sheets: one gap column

add("PLAN", "POWER & FUEL ABP PLAN", "powerfuel-plan", "Annual power and fuel plan — Power & fuel ABP plan",
    "The FY-26-27 power and fuel plan by store and month: sale plan and last year's sale, finance and retail budgets, the two gaps and the reason, "
    "actuals to last month, PSF and power and fuel as a % of sales. Same as the POWER & FUEL ABP PLAN sheet (the unlabelled key column is KEY).",
    cols(("ZONE", "A"), ("REG", "B"), ("CLS", "C"), ("LOC-CD", "D"), ("LOC-NM", "E"), ("AREA", "F", "N"), ("ST_TYP", "G"), ("OLD NEW UPC", "H"),
         ("YEAR", "I"), ("QTR", "J"), ("MONTH", "K"), ("working", "L", "N"), ("GROUP-GL", "M"), ("PNL-HEAD", "N"), ("STATS", "O"),
         ("STATS (2)", "P"), ("OP-DT", "Q", "D"), ("KEY", "R"))
    + _fig("S", _SALE + _BGT + [("GAP-FINANCE VS RETAIL", "N"), ("GAP-LY VS RETAIL", "N"), ("REASON", "T"), ("REMARKS", "T")] + _ACT + _PCT),
    7, [("ZONE", "select"), ("REG", "select"), ("CLS", "select"), ("LOC-CD", "contains"), ("LOC-NM", "contains"), ("ST_TYP", "select"),
        ("OLD NEW UPC", "select"), ("YEAR", "select"), ("QTR", "select"), ("MONTH", "select"), ("GROUP-GL", "select"),
        ("PNL-HEAD", "select"), ("STATS", "select"), ("REASON", "select"), ("OP-DT", "date")], 38, month_date="MONTH")

add("ONELINER", "ONE LINER-ANNUAL", "powerfuel-oneliner", "Annual power and fuel plan — One liner (annual)",
    "One line per store and GL: sale plan and last year's sale, budgets, the gap and its reason, actuals to last month, PSF, growth and power and fuel "
    "as a % of sales. Same as the ONE LINER-ANNUAL sheet (the #N/A column is left out).",
    cols(("ZONE", "A"), ("REG", "B"), ("CLS", "C"), ("LOC-CD", "D"), ("LOC-NM", "E"), ("AREA", "F", "N"), ("ST_TYP", "G"), ("OLD NEW UPC", "H"),
         ("YEAR", "I"), ("working", "J", "N"), ("GROUP-GL", "K"), ("PNL-HEAD", "L"), ("STATS", "M"), ("STATS (2)", "N"), ("OP-DT", "O", "D"))
    + _fig("Q", _SALE + _BGT + _ROLL + _ACT + [("ANNUAL SSG G/DG", "N"), ("ANNUAL CO G/DG", "N")] + _PCT),
    7, [("ZONE", "select"), ("REG", "select"), ("CLS", "select"), ("LOC-CD", "contains"), ("LOC-NM", "contains"), ("ST_TYP", "select"),
        ("OLD NEW UPC", "select"), ("YEAR", "select"), ("GROUP-GL", "select"), ("PNL-HEAD", "select"), ("STATS", "select"),
        ("REASON", "select"), ("OP-DT", "date")], 37)

add("CLUSTER", "CLUSTER WISE", "powerfuel-cluster", "Annual power and fuel plan — Cluster wise",
    "Per cluster and GL: sale plan and last year's sale, budgets, the gap and its reason, actuals, PSF, growth and power and fuel as a % of sales. "
    "Same as the CLUSTER WISE sheet (the #REF! column is left out).",
    cols(("ZONE", "A"), ("REG", "B"), ("CLS", "C"), ("GROUP-GL", "D"), ("PNL-HEAD", "E"), ("STATS", "F"), ("STATS (2)", "G"), ("OP-DT", "H", "D"))
    + _fig("J", _SALE + _BGT + _ROLL + _ACT + _OLD + _PCT),
    7, [("ZONE", "select"), ("REG", "select"), ("CLS", "select"), ("GROUP-GL", "select"), ("PNL-HEAD", "select"), ("STATS", "select"),
        ("REASON", "select")], 32)

add("REGION", "REG WISE", "powerfuel-region", "Annual power and fuel plan — Region wise",
    "Per region and GL: sale plan and last year's sale, budgets, the gap, actuals, PSF, growth and power and fuel as a % of sales. Same as the "
    "REG WISE sheet.",
    cols(("ZONE", "A"), ("REG", "B"), ("GROUP-GL", "C"), ("PNL-HEAD", "D"))
    + _fig("F", _SALE + _BGT + _ROLL + _ACT + _OLD + _PCT),
    7, [("ZONE", "select"), ("REG", "select"), ("GROUP-GL", "select"), ("PNL-HEAD", "select")], 28)

add("ZONE", "ZONE WISE", "powerfuel-zone", "Annual power and fuel plan — Zone wise",
    "Per zone and GL: store area, sale plan and last year's sale, budgets, the gap, actuals, PSF, growth and power and fuel as a % of sales, with the "
    "project assignee. Same as the ZONE WISE sheet (the #REF! column is left out; PROJECT ASSING is spelled as in the sheet).",
    cols(("ZONE", "A"), ("GROUP-GL", "B"), ("PNL-HEAD", "C"), ("OLD ST AREA", "D", "N"), ("TTL ST_AREA", "E", "N"), ("OP-DT", "F", "D"))
    + _fig("H", _SALE + _BGT + _ROLL + _ACT + _OLD + _PCT) + cols(("PROJECT ASSING", "AE")),
    7, [("ZONE", "select"), ("GROUP-GL", "select"), ("PNL-HEAD", "select"), ("PROJECT ASSING", "select")], 31)

BY_KEY = {t["key"]: t for t in TABLES}
