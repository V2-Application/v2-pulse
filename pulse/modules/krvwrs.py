"""Retail Support > Y/N (Detailed): NEW-KARMA REVIEW-RPT's Employee Report for RETAIL SUPPORT, DEPARTMENT WISE and SUB-DEPT WISE, 24-Dec-2026.

User (V65022): "Copy of NEW-KARMA REVIEW-RPT-2026-12-23 (sheet - employee report) ... make YN report in this same excel format under
Retail Support under YN folder in detailed section: 1. department wise 2. sub-dept wise"; then "Dept means only retail support and
sub dept-1 as follow in ss" (the Employee Report filtered to DEPT = RETAIL SUPPORT) and, asked, department wise = the employee rows.
One page /karma-review-yn, a tab per view, both only DEPT = RETAIL SUPPORT.

  DEPARTMENT WISE  the Employee Report as it is (krvw_spec.json sheet EMP - the SCM copy of the same workbook: headings, grouped
                   headers, header colour), one row per Retail Support employee; E-CODE, SUB-DEPT-2 / 3, LOC and Project name
                   hidden at first, as in the user's Excel (shown again by "Show hidden columns").
  SUB-DEPT WISE    the same columns, every employee grouped by SUB-DEPT-1 (RETAIL ADMIN, RETAIL FINANCE, RETAIL HR ...), each
                   group headed by its total row ("RETAIL HR TOTAL (15 EMP)"), the RETAIL SUPPORT total on top. Total rows:
                     YES/NO HRS       averaged per employee, as HH:MM: T-1D over the employees not on leave that day, L7D / L30D over all
                     MAKER/CHECKER    BGT / ACT summed, ACH% = ACT / BGT
                     Effective Days   L7D (hidden, as in the Excel) and FILL COUNT summed, FILL RATE = FILL COUNT / L7D
                     PENDING / Task Raised / Task Completed / Delegated Task  summed
  DETAILED         31-Dec-2026 (V64150: "add the detailed tab of this yes no data pick from karma employee wise"): every Yes/No line of the
                   day, KARMA.YES_NO_REPORT (the Karma sync, ~04:00 IST; ACT_DATE = the report date), one grand TOTAL, no employee subtotals; an
                   employee of the list with no line that day has one row, ACT SUBJECT = ON LEAVE / NOT FILLED. Karma sends only
                   filled lines, so a planned task nobody filled is not here. Read with the MIS reader (as kkra.py: the portal's
                   own role reads the PULSE schema only). A tab of the page, no library link of its own.
  Data    live from Snowflake PULSE.V_BI_KARMA_REVIEW (one row per employee per REPORT_DATE), read once per sheet and cached
          (sopchk.CACHE_SECONDS); nothing built or scheduled. The date picker lists the view's dates.
  Seed    the folder's name holds a "/" ("Y/N"), which sopchk.Pack.seed reads as a path, so this pack files its links itself (as krvw.py).
Gate: reports.view."""
import logging
import time

from fastapi import APIRouter, HTTPException

from . import sopchk
from .mis_explorer_engine import make_reader
from .rs_live import _cell

PAGE = "/karma-review-yn"
API = "/api/v1/karma-review-yn"
TITLE = "KARMA REVIEW Y/N"
TREE, FOLDER = "custom:retailsupport", "Y/N"
SRC = "V2RETAIL.PULSE.V_BI_KARMA_REVIEW"
DEPT = "RETAIL SUPPORT"
WHERE = "upper(trim(DEPT)) = '%s'" % DEPT
# The Employee Report's look (read from the workbook with Excel, 24-Dec-2026): header fill #9BC2E6, bold black, 3 header rows
# merged as below; a thin yellow column before each measure block; panes frozen after RPT-MANAGER; hidden columns as in the sheet.
# Conditional formats: Y/N hours "L" yellow (#FFEB9C), under 06:00 pink (#FFC7CE); counts > 0 grey (#D0CECE); ACH% / FILL RATE a
# red - yellow - green scale (#F8696B / #FFEB84 / #63BE7B).
BG = "#9BC2E6"
RED, YEL, GRN = "#F8696B", "#FFEB84", "#63BE7B"
HRS_RULES = [["eq", "L", "warn"], ["hlt", 360, "bad"]]           # the page's xwarn / xbad = Excel's yellow / pink styles
GREY = [["gt", 0, "grey"]]                                          # td.xgrey in pulse/krvwrs/index.html
ACH_SCALE = [[0, RED], [0.5, YEL], [1, GRN]]                        # Excel: min / 50th percentile / max
FILL_SCALE = [[0, RED], [0.999, YEL], [1, GRN]]                     # min 0, median and max 100% in the sheet: below 100% red..yellow


def _hm(x, pad=True):
    """Hours (float) -> 'HH:MM' text, as the Excel shows them (hh:mm)."""
    m = "round((%s) * 60)" % x
    h = "lpad(to_varchar(floor(%s / 60)), 2, '0')" % m if pad else "to_varchar(floor(%s / 60))" % m
    return "iff(%s is null, null, %s || ':' || lpad(to_varchar(mod(%s, 60)), 2, '0'))" % (x, h, m)


def _day(d):
    return "%(asof)s" if d else "(select max(REPORT_DATE) from %s)" % SRC


def _col(name, fmt="text", groups=(), cw=None, al=None, **kw):
    c = {"groups": list(groups), "gbg": [BG] * len(groups), "name": name, "fmt": fmt, "bg": BG, "fg": "#000000",
         "al": al or ("r" if fmt in ("num", "pct") else "l")}
    if cw:
        c["cw"] = cw
    if fmt == "pct":
        c["dp"] = 0   # 0%, as the Excel
    return dict(c, **kw)


def _ratio(a, b, agg):
    return ("iff(coalesce(sum(%s), 0) = 0, null, sum(%s) / sum(%s))" % (b, a, b) if agg
            else "iff(coalesce(%s, 0) = 0, null, %s / %s)" % (b, a, b))


def _measures(agg):
    """The measure blocks, the Excel's order: [(column, expression)]. agg = per SUB-DEPT-1 (sums / averages) else per employee."""
    S = (lambda x: "sum(%s)" % x) if agg else (lambda x: x)
    hrs = ([_hm("avg(iff(ON_LEAVE = 0, YN_HRS, null))"), _hm("avg(YN_HRS_L7D)"), _hm("avg(YN_HRS_L30D)")] if agg else
           ["iff(upper(trim(YN_HRS_TEXT)) = 'L', 'L', %s)" % _hm("YN_HRS"), _hm("YN_HRS_L7D"), _hm("YN_HRS_L30D")])
    g = "YES/NO HRS (AVG / EMP)" if agg else "YES/NO HRS"
    out = [(_col(n, "text", [g], al="c", rules=HRS_RULES, **({"sep": True} if i == 0 else {})), hrs[i])
           for i, n in enumerate(("T-1D", "L7D", "L30D"))]
    for i, (p, k) in enumerate((("T-1D", "1D"), ("L7D", "7D"), ("L30D", "30D"))):
        grp = ["MAKER/CHEKER-QTY", p]
        out += [(_col("BGT", "num", grp, rules=GREY, **({"sep": True} if i == 0 else {})), S("MC_BGT_" + k)),
                (_col("ACT", "num", grp, rules=GREY), S("MC_ACT_" + k)),
                (_col("ACH%", "pct", grp, scale=ACH_SCALE), _ratio("MC_ACT_" + k, "MC_BGT_" + k, agg))]
    out += [(_col("L7D", "num", ["Effective Days"], rules=GREY, xhide=True), S("EFF_DAYS_L7D")),
            (_col("L7D FILL COUNT", "num", ["Effective Days"], rules=GREY, xhide=True), S("L7D_FILL_COUNT")),
            (_col("L7D FILL RATE", "pct", ["Effective Days"], scale=FILL_SCALE, sep=True), _ratio("L7D_FILL_COUNT", "EFF_DAYS_L7D", agg)),
            (_col("OVER AGEING", "num", ["PENDING TASK Q"], rules=GREY, sep=True), S("PENDING_OVER_AGEING")),
            (_col("PENDING", "num", ["PENDING TASK Q"], rules=GREY), S("PENDING"))]
    for grp, k in (("Task Raised", "RAISED"), ("Task Completed", "COMPLETED"), ("Delegated Task", "DELEGATED")):
        out += [(_col(n, "num", [grp], rules=GREY, **({"sep": True} if n == "TD" else {})), S("TASK_%s_%s" % (k, n)))
                for n in ("TD", "L7D", "L30D")]
    return out


def _number(pairs):
    cols = []
    for i, (c, _x) in enumerate(pairs):
        cols.append(dict(c, col="C%03d" % (i + 1)))
    return cols, [x for _c, x in pairs]


# ---------------------------------------------------------------- DEPARTMENT WISE: the Employee Report's rows, Retail Support
_EMP = _number([
    (_col("E-CODE", cw=60, xhide=True), "E_CODE"), (_col("Emp Name", cw=170), "EMP_NAME"), (_col("DEPT", cw=95), "DEPT"),
    (_col("SUB-DEPT-1", cw=150), "SUB_DEPT_1"), (_col("SUB-DEPT-2", cw=120, xhide=True), "SUB_DEPT_2"),
    (_col("SUB-DEPT-3", cw=120, xhide=True), "SUB_DEPT_3"), (_col("LOC", cw=60, xhide=True), "LOC"), (_col("DESG", cw=110), "DESG"),
    (_col("Projects", "num", cw=60, xhide=True), "PROJECT_COUNT"), (_col("Project name", cw=200, xhide=True), "PROJECT_NAMES"),
    (_col("RPT-MANAGER", cw=140, xfz=True), "RPT_MANAGER"), (_col("RPT-MANAGER-ECODE", cw=80, xhide=True), "RPT_MANAGER_ECODE"),
] + _measures(False))


def _emp_sql(d):
    cols, xs = _EMP
    return ("(select REPORT_DATE as AS_OF, row_number() over (order by SUB_DEPT_1, EMP_NAME, E_CODE) as ROW_NO, %s from %s"
            " where REPORT_DATE = %s and %s) kr" % (", ".join("%s as C%03d" % (x, i + 1) for i, x in enumerate(xs)), SRC, _day(d), WHERE))


# ---------------------------------------------------------------- SUB-DEPT WISE: every employee, grouped by SUB-DEPT-1
# 24-Dec-2026 (user: "in sub dept wise it should be in detail, like for retail hr it should be 15 rows for all details"): the
# DEPARTMENT WISE columns, the employees under their SUB-DEPT-1, each group headed by its total row ("RETAIL HR TOTAL (15 EMP)",
# sums / Y/N hours averaged as _measures(True)), the RETAIL SUPPORT total on top. A group row keeps its DEPT / SUB-DEPT-1, so the
# SUB-DEPT-1 filter keeps it with its employees; the page draws it bold (rule "subt" on Emp Name, pulse/krvwrs/index.html).
SUBT = " TOTAL ("
_SUB_COLS = [dict(c, rules=[["has", SUBT, "subt"]]) if c["name"] == "Emp Name" else dict(c) for c in _EMP[0]]
_AGG_X = [x for _c, x in _measures(True)]


def _grp_ident(label, sub):
    """The identity columns (E-CODE .. RPT-MANAGER-ECODE) of a total row: label = its first column (TOTAL for the grand total)."""
    name = "%s || '%s' || count(*) || ' EMP)'" % (sub if sub else "'GRAND'", SUBT)   # GRAND: a SUB-DEPT-1 is also named RETAIL SUPPORT
    return [label, name, "'%s'" % DEPT, sub or "null", "null", "null", "null", "null", "sum(PROJECT_COUNT)", "null", "null", "null"]


def _sub_sql(d):
    """AS_OF, ROW_NO (0 = the grand TOTAL), C001..: per SUB-DEPT-1 its total row, then its employees (d bound as %(asof)s)."""
    xs = _EMP[1]
    n = len(xs)
    emp = ", ".join("%s as C%03d" % (x, i + 1) for i, x in enumerate(xs))
    grp = ", ".join("%s as C%03d" % (x, i + 1) for i, x in enumerate(_grp_ident("null", "SD") + _AGG_X))
    tot = ", ".join("%s as C%03d" % (x, i + 1) for i, x in enumerate(_grp_ident("'TOTAL'", None) + _AGG_X))
    cs = ", ".join("C%03d" % (i + 1) for i in range(n))
    base = ("select b.*, coalesce(nullif(trim(SUB_DEPT_1), ''), '-') as SD from %s b where REPORT_DATE = %s and %s" % (SRC, _day(d), WHERE))
    return ("(with b as (%s), u as ("
            " select REPORT_DATE as AS_OF, SD, 1 as K, EMP_NAME as N, E_CODE as E, %s from b"
            " union all select max(REPORT_DATE), SD, 0, null, null, %s from b group by SD"
            " union all select max(REPORT_DATE), null, -1, null, null, %s from b)"
            " select AS_OF, iff(K = -1, 0, row_number() over (order by iff(K = -1, 0, 1), lower(SD), K, N, E)) as ROW_NO, %s from u) kr"
            % (base, emp, grp, tot, cs))


# ---------------------------------------------------------------- DETAILED: every Yes/No line, employee wise
LINES = "V2RETAIL.KARMA.YES_NO_REPORT"
_read, _connect = make_reader("karma-review-yn")


def _dash(x):
    return "nullif(trim(%s), '-')" % x     # Karma writes '-' for none (a line that was not planned)


def _qty(x):
    return "try_to_number(%s, 18, 2)" % x


CLIP = ["has", "", "clip"]              # one line, the full text on hover (td.xclip in pulse/krvwrs/index.html)
_P, _A, _Q = ["PLANNED (BGT)"], ["FILLED (ACT)"], ["QTY"]
# (column, a line's value, the grand total); v = V_BI_KARMA_REVIEW, y = the line
_DET = [
    (_col("E-CODE", cw=65), "E_CODE", "'TOTAL'"),
    (_col("Emp Name", cw=190, rules=[["has", SUBT, "subt"]]), "EMP_NAME", 
     "'GRAND%s' || count(ITEM_ID) || ' LINES)'" % SUBT),
    (_col("DEPT", cw=95), "DEPT", "'%s'" % DEPT), (_col("SUB-DEPT-1", cw=130), "SUB_DEPT_1", "null"),
    (_col("SUB-DEPT-2", cw=120, xhide=True), "SUB_DEPT_2", "null"), (_col("SUB-DEPT-3", cw=120, xhide=True), "SUB_DEPT_3", "null"),
    (_col("LOC", cw=60, xhide=True), "LOC", "null"), (_col("DESG", cw=110), "DESG", "null"),
    (_col("RPT-MANAGER", cw=140), "RPT_MANAGER", "null"),
    (_col("DATE", cw=85, al="c"), "to_varchar(REPORT_DATE, 'DD-Mon-YYYY')", "to_varchar(max(REPORT_DATE), 'DD-Mon-YYYY')"),
    (_col("FREQ", cw=65, al="c"), "FREQ", "null"),
    (_col("SUBJECT", "text", _P, cw=230, sep=True, rules=[CLIP]), "BGT_SUBJECT", "null"), (_col("FROM", "text", _P, cw=55, al="c"), "BGT_ST", "null"),
    (_col("TO", "text", _P, cw=55, al="c"), "BGT_EN", "null"), (_col("TAT", "text", _P, cw=65, al="c"), "BGT_TAT", "null"),
    (_col("SUBJECT", "text", _A, cw=260, sep=True, rules=[["eq", "NOT FILLED", "bad"], ["eq", "ON LEAVE", "warn"], CLIP]),
     "coalesce(ACT_SUBJECT, iff(ITEM_ID is null, iff(ON_LEAVE = 1, 'ON LEAVE', 'NOT FILLED'), null))", "null"),
    (_col("FROM", "text", _A, cw=55, al="c"), "ACT_ST", "null"), (_col("TO", "text", _A, cw=55, al="c"), "ACT_EN", "null"),
    (_col("TAT DIFF", "text", _A, cw=70, al="c"), "TAT_DIFF", "null"),
    (_col("HRS", "text", _A, cw=60, al="c"), _hm("TTL_HRS"), _hm("sum(TTL_HRS)", False)),
    (_col("BGT", "num", _Q, cw=55, sep=True), "BQ", "sum(BQ)"), (_col("ACT", "num", _Q, cw=55), "AQ", "sum(AQ)"),
    (_col("ACH%", cw=60, al="c", groups=_Q), "ACH", "null"),
    (_col("REMARKS", cw=340, sep=True, rules=[CLIP]), "RMK", "null"), (_col("KRA", cw=200, xhide=True), "KRA", "null"),
    (_col("LINKED TASKS", "num", cw=65, xhide=True), "LINKED_TASKS", "sum(LINKED_TASKS)"),
    (_col("TD CLOSED TASKS", "num", cw=70, xhide=True), "TD_CLOSED_TASKS", "sum(TD_CLOSED_TASKS)"),
]
_DET_COLS = [dict(c, col="C%03d" % (i + 1)) for i, (c, *_x) in enumerate(_DET)]


def _det_sql(d):
    """AS_OF, ROW_NO (0 = the grand TOTAL), C001..: then every employee's lines of the day by time, no employee subtotals (V64150, 31-Dec-2026) (d bound as %(asof)s)."""
    pick = lambda k: ", ".join("%s as C%03d" % (x[k], i + 1) for i, x in enumerate(_DET))
    base = ("select v.REPORT_DATE, v.E_CODE, v.EMP_NAME, v.DEPT, v.SUB_DEPT_1, v.SUB_DEPT_2, v.SUB_DEPT_3, v.LOC, v.DESG, v.RPT_MANAGER, v.ON_LEAVE,"
            " y.ITEM_ID, %s as FREQ, %s as BGT_SUBJECT, %s as BGT_ST, %s as BGT_EN, %s as BGT_TAT, %s as ACT_SUBJECT, %s as ACT_ST, %s as ACT_EN, %s as TAT_DIFF,"
            " coalesce(iff(try_to_time(y.ACT_END_TIME) >= try_to_time(y.ACT_ST_TIME), datediff('minute', try_to_time(y.ACT_ST_TIME), try_to_time(y.ACT_END_TIME)) / 60, null), y.TTL_HRS) as TTL_HRS,"   # to the minute (Karma rounds 25 min to 0.42 h)
            " %s as BQ, %s as AQ, %s as ACH, %s as RMK, %s as KRA, y.LINKED_TASKS, y.TD_CLOSED_TASKS"
            " from (select * from %s where REPORT_DATE = %s and %s) v"
            " left join %s y on upper(trim(y.EMP_ID)) = upper(trim(v.E_CODE)) and y.ACT_DATE = v.REPORT_DATE"
            % (tuple(_dash("y." + x) for x in ("FREQ", "BGT_SUBJECT", "BGT_ST_TIME", "BGT_END_TIME", "BGT_TAT", "ACT_SUBJECT", "ACT_ST_TIME", "ACT_END_TIME", "TAT_DIFF"))
               + (_qty("y.BGT_QTY"), _qty("y.ACT_QTY"), _dash("y.ACH_PCT"), _dash("y.REMARKS"), _dash("y.KRA"), SRC, _day(d), WHERE, LINES)))
    return ("(with b as (%s), u as ("
            " select REPORT_DATE as AS_OF, SUB_DEPT_1 as SD, EMP_NAME as N, E_CODE as E, 1 as K, ACT_ST as T, ITEM_ID as I, %s from b"
            " union all select max(REPORT_DATE), null, null, null, -1, null, null, %s from b)"
            " select AS_OF, iff(K = -1, 0, row_number() over (order by iff(K = -1, 0, 1), lower(SD), N, E, K, T, I)) as ROW_NO, %s from u) kr"
            % (base, pick(1), pick(2), ", ".join(c["col"] for c in _DET_COLS)))


SPEC = {
    "source": "Karma app via Snowflake (PULSE.V_BI_KARMA_REVIEW, the NEW-KARMA REVIEW-RPT employee list, DEPT = RETAIL SUPPORT), live",
    "loaded_at": "",
    "sheets": [
        {"key": "DEPT", "sheet": "DEPARTMENT WISE", "kind": "detail",
         "title": "RETAIL SUPPORT Y/N PRODUCTIVITY SUMMARY - department wise (Employee Report, Retail Support employees)",
         "link_title": "KARMA REVIEW Y/N - DEPARTMENT WISE", "table": "", "depth": 3, "store_col": None, "rows": 500, "group": "",
         "export": True, "columns": _EMP[0]},
        {"key": "SUBDEPT", "sheet": "SUB-DEPT WISE", "kind": "detail",
         "title": "RETAIL SUPPORT Y/N PRODUCTIVITY SUMMARY - sub-dept wise (every employee under their SUB-DEPT-1, a total row per group)",
         "link_title": "KARMA REVIEW Y/N - SUB-DEPT WISE", "table": "", "depth": 3, "store_col": None, "rows": 500, "group": "",
         "export": True, "columns": _SUB_COLS},
        {"key": "DETAILED", "sheet": "DETAILED", "kind": "detail", "nolink": True,
         "title": "RETAIL SUPPORT Y/N DETAILED - employee wise, every Yes/No line filled in Karma that day", "table": "", "depth": 2, "store_col": None,
         "rows": 5000, "group": "", "export": True, "columns": _DET_COLS},
    ],
}
_SQL = {"DEPT": _emp_sql, "SUBDEPT": _sub_sql, "DETAILED": _det_sql}


class KrPack(sopchk.Pack):
    """sopchk.Pack over a live roll-up of V_BI_KARMA_REVIEW: any of its report dates can be picked."""

    def _run(self, key, sql, binds, parts, max_rows, uid):
        if LINES not in sql:
            return super()._run(key, sql, binds, parts, max_rows, uid)
        try:   # DETAILED: the Karma schema, cached by sopchk.Pack._data
            names, rows = _read(sql, binds or None)
        except Exception as e:  # noqa: BLE001
            logging.getLogger("pulse").warning("karma-review-yn: %s", str(e)[:300])
            raise HTTPException(502, "The Karma data could not be read from Snowflake.") from e
        return [str(n).upper() for n in names], [[_cell(v) for v in r] for r in rows[:max_rows]]

    def _asof(self, d):
        d = (d or "").strip()
        if not d:
            return None
        try:
            time.strptime(d, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(422, "Bad date.")
        return d

    def _dates(self, uid):
        names, raw = self._run("dates", "select distinct to_varchar(REPORT_DATE, 'YYYY-MM-DD') D from %s"
                               " where REPORT_DATE >= dateadd('day', -62, current_date()) order by 1 desc" % SRC, {},
                               [int(time.time() // sopchk.META_SECONDS)], 100, uid)
        return [r[0] for r in raw]

    def _meta(self, uid, d=None):
        hit = sopchk.Pack._MEM.get(("meta", self.code, d))
        if hit and time.time() - hit[0] < sopchk.META_SECONDS:
            return hit[1]
        day = "%(asof)s" if d else "(select max(REPORT_DATE) from %s)" % SRC
        sql = ("select to_varchar(max(REPORT_DATE), 'DD-Mon-YYYY') TD, to_varchar(max(REPORT_DATE), 'YYYY-MM-DD') ISO, dayname(max(REPORT_DATE)) DAY, max(LAST_REFRESHED) BUILT"
               " from %s where REPORT_DATE = %s and %s" % (SRC, day, WHERE))
        names, raw = self._run("meta", sql, {"asof": d} if d else {}, [int(time.time() // sopchk.META_SECONDS), d or ""], 1, uid)
        r = dict(zip(names, raw[0])) if raw else {}
        if not r.get("TD"):
            raise HTTPException(404 if d else 503, "No Karma review for that date." if d else "No Karma review rows yet.")
        out = ({"title": "RETAIL SUPPORT Y/N PRODUCTIVITY SUMMARY %s" % r["ISO"], "td": r["TD"], "day": r["DAY"]}, str(r.get("BUILT") or ""))
        sopchk.Pack._MEM[("meta", self.code, d)] = (time.time(), out)
        return out

    def _src(self, s, d):
        return _SQL[s["key"]](d)

    def seed(self, cur):
        """One link per sheet in Retail Support > Y/N, Detailed (idempotent). The folder must exist (rs_subjects makes it)."""
        cur.execute("select id from nav.folder where tree = %s and section = 'reports' and parent_id is null and lower(name) = lower(%s)"
                    " and not is_archived order by created_at limit 1", (TREE, FOLDER))
        f = cur.fetchone()
        if not f:
            return
        for n, s in enumerate(self.spec["sheets"]):
            if s.get("nolink"):
                continue
            code = "krvwrs-%s" % s["key"].lower()
            desc = ("%s of NEW-KARMA REVIEW-RPT's Employee Report for RETAIL SUPPORT: the same column blocks, headings and colours as the "
                    "Excel; %s." % (s["sheet"].title(), self.spec["source"]))
            cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                        " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s,'report_detail') on conflict (code) do update"
                        " set name = excluded.name, description = excluded.description, url = excluded.url, matrix = excluded.matrix"
                        " returning id", (code, s["link_title"], desc, self.owner, "%s?sheet=%s" % (self.page, s["key"]), [self.tag, "Excel"]))
            rpt = cur.fetchone()["id"]
            cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
            if not cur.fetchone():
                cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s,'report',%s,%s)", (f["id"], rpt, 200 + n))


try:
    KRYN = KrPack("krvwrs", API, PAGE, SPEC, {}, [], "Karma Review Y/N", tree=TREE, owner="RETAIL_OPS")
    router = KRYN.router
except Exception:  # noqa: BLE001 - never stops the app
    logging.getLogger("pulse").exception("KARMA REVIEW Y/N (Retail Support) not loaded")
    KRYN, router = None, APIRouter()


def seed(cur):
    if KRYN:
        KRYN.seed(cur)
