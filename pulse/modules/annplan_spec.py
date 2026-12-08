"""ANNUAL SALES PLAN-26-27 UPDATED WITH OCT REVISED BGT-FINAL.xlsx: one table / report per data sheet, with the sheet's own header names.

Shared by the Snowflake loader (load_annplan.py) and the V2Pulse module (annualplan.py). Types: T text, N number, D date. Header cells
that repeat get a numbered suffix; columns with no header and no useful data are left out (the #REF! helper column on the roll-up sheets);
the unlabelled key column on the plan sheets is kept as KEY. The 2-cell scratch sheet 'Sheet1' is not loaded.
SALES also carries MONTH_DATE (the first day of MONTH, e.g. DEC-26 -> 2026-12-01) so months sort in time order in the dashboard."""
import re

PULSE = "V2RETAIL.PULSE"
SOURCE_FILE = "ANNUAL SALES PLAN-26-27 UPDATED WITH OCT REVISED BGT-FINAL.xlsx"
HO = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "FINANCE", "ZONAL_HEAD", "REGIONAL_HEAD"]
MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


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


def add(key, sheet, code, title, desc, columns, start, filters, ncols, month_date=None):
    taken, names = ["ROW_NO", "SHEET_NAME", "MONTH_DATE"], []
    for display, idx, ty in columns:
        sn = snake(display, taken)
        taken.append(sn)
        names.append(sn)
    TABLES.append(dict(key=key, sheet=sheet, code=code, title=title, desc=desc, columns=columns, snakes=names, start=start, filters=filters,
                       ncols=ncols, month_date=month_date, table="RPT_ANNPLAN_" + key, view="V_BI_ANNPLAN_" + key))


_MEAS = ("BGT", "ACT")
_SALES_COLS = cols(("ZONE", "A"), ("REG", "B"), ("CLS", "C"), ("LOC-CD", "D"), ("LOC-NM", "E"), ("AREA", "F", "N"), ("STATE", "G"),
                   ("OLD NEW UPC", "H"), ("TD STATUS", "I"), ("SEP-OCT OP PLAN", "J", "N"), ("FESTIVAL  CALENDER HL", "K"),
                   ("FESTIVAL START", "L", "D"), ("FESTIVAL END", "M", "D"), ("IMPACT DAYS", "N", "N"), ("YEAR", "O"), ("QTR", "P"),
                   ("MONTH", "Q"), ("working", "R", "N"), ("GROUP-GL", "S"), ("PNL-HEAD", "T"), ("STATS", "U"), ("STATS (2)", "V"),
                   ("OP-DT", "W", "D"), ("KEY", "X"), ("PLANNINGBGT-FY-2026-27", "Y", "N"), ("FINANCE BGT-FY-2026-27", "Z", "N"),
                   ("RETAIL BGT-FY-2026-27", "AA", "N"), ("GAP", "AB", "N"), ("FINANCE ACT YTLM", "AC", "N"), ("RETAIL ACT YTLM", "AD", "N"),
                   ("LM", "AE", "N"), ("ACT FY-2025-26", "AF", "N"), ("YTLM VAL", "AG", "N"), ("YTLM AVG", "AH", "N"), ("BGT PSF", "AI", "N"),
                   ("LYSM PSF", "AJ", "N"), ("YTLM PSF", "AK", "N"), ("ANNUAL SSG G/DG", "AL", "N"), ("ANNUAL CO G/DG", "AM", "N"),
                   ("% TO  SALES", "AN", "N"), ("LYSP GW%", "AO", "N"))
add("SALES", "SALES ABP PLAN", "annplan-sales", "Annual sales plan — Sales ABP plan",
    "The FY-26-27 sales plan by store, month and P&L head: planning, finance and retail budgets, the gap, actuals to last month, last year "
    "and the PSF and growth figures. Same as the SALES ABP PLAN sheet (the unlabelled key column is shown as KEY).",
    _SALES_COLS, 7,
    [("ZONE", "select"), ("REG", "select"), ("CLS", "select"), ("LOC-CD", "contains"), ("LOC-NM", "contains"), ("STATE", "select"),
     ("OLD NEW UPC", "select"), ("TD STATUS", "select"), ("YEAR", "select"), ("QTR", "select"), ("MONTH", "select"),
     ("GROUP-GL", "select"), ("PNL-HEAD", "select"), ("STATS", "select"), ("FESTIVAL START", "date")], 41, month_date="MONTH")

_ONE = cols(("ZONE", "A"), ("REG", "B"), ("CLS", "C"), ("LOC-CD", "D"), ("LOC-NM", "E"), ("AREA", "F", "N"), ("ST_TYP", "G"),
            ("OLD NEW UPC", "H"), ("YEAR", "I"), ("working", "J", "N"), ("GROUP-GL", "K"), ("PNL-HEAD", "L"), ("STATS", "M"), ("STATS (2)", "N"),
            ("OP-DT", "O", "D"), ("KEY", "P"), ("FINANCE BGT-FY-2026-27", "Q", "N"), ("FINANCE BGT-FY-2026-27 (2)", "R", "N"),
            ("RETAIL BGT-FY-2026-27", "S", "N"), ("GAP - PLAN VS RETAIL", "T", "N"), ("GAP - LY VS RETAIL", "U", "N"), ("REMARKS", "V"),
            ("FINANCE ACT YTLM", "W", "N"), ("RETAIL ACT YTLM", "X", "N"), ("LM", "Y", "N"), ("ACT FY-2025-26", "Z", "N"),
            ("YTLM VAL", "AA", "N"), ("YTLM AVG", "AB", "N"), ("BGT PSF", "AC", "N"), ("LYSM PSF", "AD", "N"), ("YTLM PSF", "AE", "N"),
            ("ANNUAL SSG G/DG", "AF", "N"), ("ANNUAL CO G/DG", "AG", "N"), ("% TO  SALES", "AH", "N"), ("LYSP GW%", "AI", "N"))
add("ONELINER", "ONE LINER-ANNUAL", "annplan-oneliner", "Annual sales plan — One liner (annual)",
    "One line per store, year and P&L head: the finance and retail budgets, the two gaps (plan vs retail, last year vs retail), actuals to "
    "last month and the growth figures. Same as the ONE LINER-ANNUAL sheet (FINANCE BGT-FY-2026-27 appears twice in the sheet).",
    _ONE, 7,
    [("ZONE", "select"), ("REG", "select"), ("CLS", "select"), ("LOC-CD", "contains"), ("LOC-NM", "contains"), ("ST_TYP", "select"),
     ("OLD NEW UPC", "select"), ("YEAR", "select"), ("GROUP-GL", "select"), ("PNL-HEAD", "select"), ("STATS", "select"), ("OP-DT", "date")], 35)

def _tail(first_letter):
    """The 17 figure columns every roll-up sheet ends with, starting at the planning budget column."""
    names = [("PLANNINGBGT-FY-2026-27", "N"), ("FINANCE BGT-FY-2026-27", "N"), ("RETAIL BGT-FY-2026-27", "N"), ("GAP - PLAN VS RETAIL", "N"),
             ("GAP - LY VS RETAIL", "N"), ("REMARKS", "T"), ("FINANCE ACT YTLM", "N"), ("RETAIL ACT YTLM", "N"), ("LM", "N"),
             ("ACT FY-2025-26", "N"), ("YTLM VAL", "N"), ("YTLM AVG", "N"), ("BGT PSF", "N"), ("LYSM PSF", "N"), ("YTLM PSF", "N"),
             ("OLD ST_FY 25-26", "N"), ("OLDST_ FY-26-27", "N"), ("ANNUAL SSG G/DG", "N"), ("ANNUAL CO G/DG", "N"), ("% TO  SALES", "N"),
             ("LYSP GW%", "N")]
    base = _ci(first_letter)
    out = []
    for i, (n, t) in enumerate(names):
        letters, k = "", base + i
        while k:
            k, r = divmod(k - 1, 26)
            letters = chr(65 + r) + letters
        out.append((n, letters, t))
    return cols(*out)


add("ZONE", "ZONE WISE", "annplan-zone", "Annual sales plan — Zone wise",
    "Per zone and P&L head: store area, the budgets, the gaps, actuals, PSF and growth. Same as the ZONE WISE sheet "
    "(the sheet's #REF! helper column is left out).",
    cols(("ZONE", "A"), ("GROUP-GL", "B"), ("PNL-HEAD", "C"), ("OLD ST AREA", "D", "N"), ("TTL ST_AREA", "E", "N"), ("OP-DT", "F", "D")) + _tail("H"),
    7, [("ZONE", "select"), ("GROUP-GL", "select"), ("PNL-HEAD", "select")], 28)
add("CLUSTER", "CLUSTER WISE", "annplan-cluster", "Annual sales plan — Cluster wise",
    "Per cluster and P&L head: the budgets, the gaps, actuals, PSF and growth. Same as the CLUSTER WISE sheet "
    "(the sheet's #REF! helper column is left out).",
    cols(("ZONE", "A"), ("REG", "B"), ("CLS", "C"), ("GROUP-GL", "D"), ("PNL-HEAD", "E"), ("STATS", "F"), ("STATS (2)", "G"),
         ("OP-DT", "H", "D")) + _tail("J"),
    7, [("ZONE", "select"), ("REG", "select"), ("CLS", "select"), ("GROUP-GL", "select"), ("PNL-HEAD", "select"), ("STATS", "select")], 30)
add("REGION", "REG WISE", "annplan-region", "Annual sales plan — Region wise",
    "Per region and P&L head: the budgets, the gaps, actuals, PSF and growth. Same as the REG WISE sheet.",
    cols(("ZONE", "A"), ("REG", "B"), ("GROUP-GL", "C"), ("PNL-HEAD", "D")) + _tail("F"),
    7, [("ZONE", "select"), ("REG", "select"), ("GROUP-GL", "select"), ("PNL-HEAD", "select")], 26)
add("FESTIVAL", "STATE WISE FESTIVAL (DATE)", "annplan-festival", "Annual sales plan — State wise festival (date)",
    "The festival calendar by state, 2025-2027: festival, year, month, festival day, the impact period (start and end) and the impact days. "
    "Same as the STATE WISE FESTIVAL (DATE) sheet (the unlabelled key columns C and O are shown as COMB 2 and FLAG).",
    cols(("STATE", "A"), ("COMB", "B"), ("COMB 2", "C"), ("FESTIVAL", "D"), ("YEAR", "E"), ("MONTH", "F"), ("MONTH FORMULA", "G", "N"),
         ("VALUE", "H", "N"), ("FESTIVAL DAY", "I", "D"), ("PERIOD - START DT", "J", "D"), ("PERIOD - END DT", "K", "D"),
         ("IMPACT DAYS", "L", "N"), ("MONTH (2)", "M"), ("DAY", "N"), ("FLAG", "O", "N")),
    6, [("STATE", "select"), ("FESTIVAL", "contains"), ("YEAR", "select"), ("MONTH", "select"), ("DAY", "select"), ("FESTIVAL DAY", "date")], 15)

BY_KEY = {t["key"]: t for t in TABLES}
