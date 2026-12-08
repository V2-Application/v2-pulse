"""RENT ABP PLAN-FY-26-27-FINAL VETTED.xlsx: one table / report per data sheet, with the sheet's own header names.

Shared by the Snowflake loader (load_rentplan.py) and the V2Pulse module (rentplan.py). Same design as annplan_spec.py (the Annual Sales Plan);
this workbook adds SALE PLAN FY-26-27, SALE ACT FY-25-26, REASON and the two % TO SALES columns, and has no planning budget or festival sheet.
Types: T text, N number, D date. Repeated headers get a numbered suffix; the #REF! helper column on the roll-up sheets is left out;
the unlabelled key column on the plan sheets is KEY and the unlabelled name column on ZONE WISE is NAME (AD). RENT ABP PLAN also carries MONTH_DATE
(the first day of MONTH, e.g. APR-26 -> 2026-04-01) so months sort in time order."""
import re

PULSE = "V2RETAIL.PULSE"
SOURCE_FILE = "RENT ABP PLAN-FY-26-27-FINAL VETTED.xlsx"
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
                       ncols=ncols, month_date=month_date, table="RPT_RENTPLAN_" + key, view="V_BI_RENTPLAN_" + key))


def _fig(first_letter, names):
    """Consecutive figure columns starting at first_letter: [(display, type)] -> cols."""
    base = _ci(first_letter)
    return cols(*[(n, _letters(base + i), t) for i, (n, t) in enumerate(names)])


# the 4 columns that lead the figures on every sheet
_HEAD = [("SALE PLAN FY-26-27", "N"), ("SALE ACT FY-25-26", "N"), ("FINANCE BGT-FY-2026-27", "N"), ("RETAIL BGT-FY-2026-27", "N"), ("GAP", "N")]
_ACTS = [("FINANCE ACT YTLM", "N"), ("RETAIL ACT YTLM", "N"), ("LM", "N"), ("ACT FY-2025-26", "N"), ("YTLM VAL", "N"), ("YTLM AVG", "N"),
         ("BGT PSF", "N"), ("LYSM PSF", "N"), ("YTLM PSF", "N")]
_TAIL = [("% TO  SALES FY-26-27", "N"), ("% TO  SALES FY-25-26", "N"), ("LYSP GW%", "N")]
_OLD = [("OLD ST_FY 25-26", "N"), ("OLDST_ FY-26-27", "N"), ("ANNUAL SSG G/DG", "N"), ("ANNUAL CO G/DG", "N")]

add("PLAN", "RENT ABP PLAN", "rentplan-plan", "Annual rent plan — Rent ABP plan",
    "The FY-26-27 rent (GL) plan by store and month: sale plan and last year's sale, finance and retail budgets, the gap and its reason, actuals to "
    "last month, last year, PSF and rent as a % of sales. Same as the RENT ABP PLAN sheet (the unlabelled key column is shown as KEY).",
    cols(("ZONE", "A"), ("REG", "B"), ("CLS", "C"), ("LOC-CD", "D"), ("LOC-NM", "E"), ("AREA", "F", "N"), ("ST_TYP", "G"), ("OLD NEW UPC", "H"),
         ("YEAR", "I"), ("QTR", "J"), ("MONTH", "K"), ("working", "L", "N"), ("GROUP-GL", "M"), ("PNL-HEAD", "N"), ("STATS", "O"),
         ("STATS (2)", "P"), ("OP-DT", "Q", "D"), ("KEY", "R"))
    + _fig("S", _HEAD[:4] + [("GAP", "N"), ("REASON", "T"), ("REMARKS", "T")] + _ACTS[:0])
    + _fig("Z", _ACTS) + _fig("AI", _TAIL),
    7, [("ZONE", "select"), ("REG", "select"), ("CLS", "select"), ("LOC-CD", "contains"), ("LOC-NM", "contains"), ("ST_TYP", "select"),
        ("OLD NEW UPC", "select"), ("YEAR", "select"), ("QTR", "select"), ("MONTH", "select"), ("GROUP-GL", "select"),
        ("PNL-HEAD", "select"), ("STATS", "select"), ("REASON", "select"), ("OP-DT", "date")], 37, month_date="MONTH")

add("ONELINER", "ONE LINER-ANNUAL", "rentplan-oneliner", "Annual rent plan — One liner (annual)",
    "One line per store, year and GL: sale plan and last year's sale, finance and retail budgets, the gap and its reason, actuals to last month and "
    "the growth and rent-to-sales figures. Same as the ONE LINER-ANNUAL sheet (the sheet's #REF! key column is left blank).",
    cols(("ZONE", "A"), ("REG", "B"), ("CLS", "C"), ("LOC-CD", "D"), ("LOC-NM", "E"), ("AREA", "F", "N"), ("ST_TYP", "G"), ("OLD NEW UPC", "H"),
         ("YEAR", "I"), ("working", "J", "N"), ("GROUP-GL", "K"), ("PNL-HEAD", "L"), ("STATS", "M"), ("STATS (2)", "N"), ("OP-DT", "O", "D"),
         ("KEY", "P"))
    + _fig("Q", _HEAD + [("REASON", "T"), ("REMARKS", "T")]) + _fig("X", _ACTS[:9]) + _fig("AG", [("ANNUAL SSG G/DG", "N"), ("ANNUAL CO G/DG", "N")] + _TAIL),
    7, [("ZONE", "select"), ("REG", "select"), ("CLS", "select"), ("LOC-CD", "contains"), ("LOC-NM", "contains"), ("ST_TYP", "select"),
        ("OLD NEW UPC", "select"), ("YEAR", "select"), ("GROUP-GL", "select"), ("PNL-HEAD", "select"), ("STATS", "select"),
        ("REASON", "select"), ("OP-DT", "date")], 37)

add("ZONE", "ZONE WISE", "rentplan-zone", "Annual rent plan — Zone wise",
    "Per zone and GL: store area, sale plan and last year's sale, budgets, the gap, actuals, PSF, growth and rent as a % of sales. Same as the ZONE WISE "
    "sheet (the #REF! helper column is left out; the unlabelled name column AD is shown as NAME (AD)).",
    cols(("ZONE", "A"), ("GROUP-GL", "B"), ("PNL-HEAD", "C"), ("OLD ST AREA", "D", "N"), ("TTL ST_AREA", "E", "N"), ("OP-DT", "F", "D"))
    + _fig("H", _HEAD + [("REMARKS", "T")]) + _fig("N", _ACTS) + _fig("W", _OLD + _TAIL) + cols(("NAME (AD)", "AD")),
    7, [("ZONE", "select"), ("GROUP-GL", "select"), ("PNL-HEAD", "select"), ("NAME (AD)", "select")], 30)

add("CLUSTER", "CLUSTER WISE", "rentplan-cluster", "Annual rent plan — Cluster wise",
    "Per cluster and GL: sale plan and last year's sale, budgets, the gap and its reason, actuals, PSF, growth and rent as a % of sales. Same as the "
    "CLUSTER WISE sheet (the #REF! helper column is left out).",
    cols(("ZONE", "A"), ("REG", "B"), ("CLS", "C"), ("GROUP-GL", "D"), ("PNL-HEAD", "E"), ("STATS", "F"), ("STATS (2)", "G"), ("OP-DT", "H", "D"))
    + _fig("J", _HEAD + [("REASON", "T"), ("REMARKS", "T")]) + _fig("Q", _ACTS) + _fig("Z", _OLD + _TAIL),
    7, [("ZONE", "select"), ("REG", "select"), ("CLS", "select"), ("GROUP-GL", "select"), ("PNL-HEAD", "select"), ("STATS", "select"),
        ("REASON", "select")], 32)

add("REGION", "REG WISE", "rentplan-region", "Annual rent plan — Region wise",
    "Per region and GL: sale plan and last year's sale, budgets, the gap, actuals, PSF, growth and rent as a % of sales. Same as the REG WISE sheet.",
    cols(("ZONE", "A"), ("REG", "B"), ("GROUP-GL", "C"), ("PNL-HEAD", "D"))
    + _fig("F", _HEAD + [("REMARKS", "T")]) + _fig("L", _ACTS) + _fig("U", _OLD + _TAIL),
    7, [("ZONE", "select"), ("REG", "select"), ("GROUP-GL", "select"), ("PNL-HEAD", "select")], 27)

BY_KEY = {t["key"]: t for t in TABLES}
