"""DESIGNATION WISE SALARY GAP REPORT as a tree (14-Dec-2026, V64150: the Retail HR Excel \\retail\\02-RETAIL-SUPPORT\\01-PAN INDIA
SUPPORT\\MOHIT SINGHAL\\03-GAP-REPORTS\\GAP_REPORT\\GAP_REPORT\\2 RETAIL HR\\PAYROLL & COMPLIANCE\\2.82 - DESIGNATION WISE HIGH SALARY
GAP\\DESIGNATION WISE SALARY GAP REPORT.xlsx "in v2pulse inside the Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT folder in the
tree format ... suppose this is dec month then it should show data of nov month and automate the month data"). The MIS grid
/mis/hr-salary-gap, filed by deploy/add_hr_salary_gap_tree.sql.

The Excel compares each store employee's monthly CTC with the average CTC of the same STATE + benchmark DESIGNATION, then sums it
up by designation, state, state-designation, store, store-designation and employee (one sheet each). Here those sheets are one
tree: STATE > STORE > DESIGNATION > EMPLOYEE (or DESIGNATION > STATE, ZONE > ... - any order), with TOTAL / SUB TOTAL rows.

MONTH: always the previous month (in December, November), from the IST date - no manual change. If the payroll of that month is
not in HRMS yet (first days of a month), the latest earlier month is shown; SALARY MONTH says which.

LOGIC (the Excel's Methodology sheet):
  employees      every employee paid that month at a STORE location (PULSE.HR_SALARY_MONTHLY, LOC_TYPE STORE, gross > 0).
                 STATUS = the employee's HRMS status today (the Excel's ACTIVE list was taken when the month was paid).
  CTC            gross earning + employer PF + employer ESIC of the month - the CTC of the HR salary reports
                 (PULSE.V_HR_LOC_SALARY_MONTHLY).
  designation    benchmark designation = HRMS designation without the NAPS / COMMANDO prefixes; SEC / SECURITY GUARD = SG.
  benchmark      STATE AVG CTC = average CTC of that month for the same state + benchmark designation. (The Excel took it from a
                 budget workbook, Store_Wise_Manpower_CTC_Budget_Report, which is not in HRMS / Snowflake.)
  gap            CTC - STATE AVG CTC; GAP % = gap / STATE AVG CTC; MONTHLY EXCESS = positive gaps only (not netted off).
  > 20% HIGHER   gap % above 20% - the Excel's HO REMARKS "Designation-wise Salary - More Than 20% Higher Salary".
Totals: EMPLOYEES, TOTAL CTC, TOTAL BENCHMARK, ABOVE AVG, MONTHLY EXCESS add up; AVG CTC / AVG BENCHMARK / AVG GAP = sums /
employees; AVG GAP % = average of the employees' gap %; ABOVE AVG % = above / employees; ACTUAL VS BENCHMARK % = CTC / benchmark - 1;
MAX EMPLOYEE GAP = the largest employee gap inside the row.

DATA: V2RETAIL.PULSE.HR_SALARY_MONTHLY (V2 Parivar HRMS payroll, refreshed daily) + GOLD.HR_HIER_STORE (zone / territory /
cluster). Read straight from Snowflake; the source is a sub-query, nothing is copied.

ACCESS: HR, EXEC and PLATFORM only (mis.py includes the router with hr_only) - employee-level salary.
"""
import collections
import datetime
import time

from .mis_explorer_engine import Explorer, make_reader
from . import rs_hier
from .mis_hr_retail_explorer import hr_only  # noqa: F401  (re-exported for mis.py)

SCH = "V2RETAIL.PULSE"
CFG_TABLE = f"{SCH}.HR_SALARY_GAP_EXP_CONFIG"   # made by the engine on an admin's first save

# previous month in IST; if its payroll is not loaded yet, the latest earlier month
_SRC = f"""(
WITH p AS (
  SELECT MAX(MONTH) AS M FROM {SCH}.HR_SALARY_MONTHLY
  WHERE MONTH <= DATEADD(month, -1, DATE_TRUNC('month', CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE))
),
e AS (
  SELECT s.MONTH, UPPER(TRIM(s.LOC_CD)) AS ST_CD, s.LOCATION AS ST_NAME, UPPER(TRIM(s.STATE)) AS STATE,
         UPPER(TRIM(s.E_CODE)) AS E_CODE, s.NAME AS EMP_NAME, UPPER(TRIM(s.DESIGNATION)) AS ORIG_DESIG, UPPER(s.STATUS) AS STATUS,
         s.JOINING_DATE AS DOJ, s.PAYABLE_DAYS,
         REGEXP_REPLACE(UPPER(TRIM(s.DESIGNATION)), '^((NAPS|COMMANDO)[^A-Z]*)+', '') AS D0,
         s.GROSS_EARNING + COALESCE(s.PF_EMPLOYER, 0) + COALESCE(s.ESIC_EMPLOYER, 0) AS CTC,
         s.REFRESHED_AT
  FROM {SCH}.HR_SALARY_MONTHLY s JOIN p ON s.MONTH = p.M
  WHERE s.LOC_TYPE = 'STORE' AND s.GROSS_EARNING > 0
),
b AS (
  SELECT e.*, IFF(D0 IN ('SEC', 'SECURITY GUARD'), 'SG', D0) AS BENCH_DESIG FROM e
),
g AS (
  SELECT b.*, AVG(CTC) OVER (PARTITION BY STATE, BENCH_DESIG) AS BENCH FROM b
)
SELECT g.ST_CD, g.ST_NAME, g.STATE, g.E_CODE, g.EMP_NAME, g.ORIG_DESIG, g.BENCH_DESIG, g.STATUS, g.DOJ, g.PAYABLE_DAYS,
       COALESCE(NULLIF(h.TERRITORY, ''), 'NOT MAPPED') AS TERRITORY, h.TERRITORY_HEAD AS TERRITORY_NM,
       COALESCE(NULLIF(h.ZONE, ''), 'NOT MAPPED') AS ZONE, h.ZM_NM,
       COALESCE(NULLIF(h.CLUSTER, ''), 'NOT MAPPED') AS CLUSTER, h.CM_NM,
       TO_CHAR(g.MONTH, 'MON-YYYY') AS SAL_MONTH, g.MONTH AS SAL_MONTH_DT,
       1 AS EMP_N, g.CTC, g.BENCH, g.CTC - g.BENCH AS GAP, (g.CTC - g.BENCH) / NULLIF(g.BENCH, 0) AS GAP_PCT,
       IFF(g.CTC > g.BENCH, 1, 0) AS ABOVE, GREATEST(g.CTC - g.BENCH, 0) AS EXCESS,
       IFF(g.CTC > g.BENCH * 1.2, 1, 0) AS GT20,
       IFF(g.CTC > g.BENCH, 'YES', 'NO') AS ABOVE_AVG,
       -- CHR(37) = the percent sign: a literal one breaks the driver's parameter formatting when a drill sends values
       IFF(g.CTC > g.BENCH * 1.2, 'Designation-wise Salary - More Than 20' || CHR(37) || ' Higher Salary', NULL) AS HO_REMARKS,
       g.REFRESHED_AT AS LAST_REFRESHED
FROM g LEFT JOIN V2RETAIL.GOLD.HR_HIER_STORE h ON h.ST_CD = g.ST_CD
) salgap"""

_read, _connect = make_reader("mis-hr-salary-gap")
_META = {"at": 0.0, "val": None}

MEASURES = []


def _m(cid, col, label, band, sql=None, fmt="q"):
    MEASURES.append({"id": cid, "col": col, "label": label, "kind": "measure", "fmt": fmt, "qty": False,
                     "sql": sql or f"SUM({col})", "band": band, "shown": True})


# the Excel's summary columns (sheets Designation Level / State Level / Store Level ...), in its order
B_EMP, B_CTC, B_GAP = "EMPLOYEES", "MONTH CTC (RS)", "GAP VS STATE AVG CTC (RS)"
_m("s_emp", "EMP_N", "EMPLOYEES", B_EMP)
_m("s_above", "ABOVE", "ABOVE STATE AVG", B_EMP)
_m("s_gt20", "GT20", "MORE THAN 20% HIGHER", B_EMP)
_m("s_above_pct", "ABOVE", "ABOVE AVG %", B_EMP, fmt="p", sql="COALESCE(SUM(ABOVE) * 100 / NULLIF(SUM(EMP_N), 0), 0)")
_m("s_avg_ctc", "CTC", "AVG CTC", B_CTC, sql="ROUND(SUM(CTC) / NULLIF(SUM(EMP_N), 0), 0)")
_m("s_avg_bench", "BENCH", "AVG STATE BENCHMARK", B_CTC, sql="ROUND(SUM(BENCH) / NULLIF(SUM(EMP_N), 0), 0)")
_m("s_ttl_ctc", "CTC", "TOTAL CTC", B_CTC, sql="ROUND(SUM(CTC), 0)")
_m("s_ttl_bench", "BENCH", "TOTAL STATE BENCHMARK", B_CTC, sql="ROUND(SUM(BENCH), 0)")
_m("s_excess", "EXCESS", "MONTHLY EXCESS VS BENCHMARK", B_GAP, sql="ROUND(SUM(EXCESS), 0)")
_m("s_avg_gap", "GAP", "AVG GAP PER EMPLOYEE", B_GAP, sql="ROUND((SUM(CTC) - SUM(BENCH)) / NULLIF(SUM(EMP_N), 0), 0)")
_m("s_max_gap", "GAP", "MAX EMPLOYEE GAP", B_GAP, sql="ROUND(MAX(GAP), 0)")
_m("s_avg_gap_pct", "GAP_PCT", "AVG GAP %", B_GAP, fmt="p", sql="COALESCE(AVG(GAP_PCT) * 100, 0)")
_m("s_act_vs_bench", "CTC", "ACTUAL VS BENCHMARK %", B_GAP, fmt="p",
   sql="COALESCE((SUM(CTC) / NULLIF(SUM(BENCH), 0) - 1) * 100, 0)")

# Detail (employee) columns - the Excel's "Employees Above Avg" sheet
DIMS = [("SAL_MONTH", "SALARY MONTH"), ("ST_CD", "STORE CODE"), ("ST_NAME", "STORE"), ("STATE", "STATE"),
        ("E_CODE", "EMPLOYEE CODE"), ("EMP_NAME", "EMPLOYEE NAME"), ("ZONE", "ZONE"), ("TERRITORY", "TERRITORY"),
        ("CLUSTER", "CLUSTER"), ("STATUS", "STATUS"), ("ORIG_DESIG", "ORIGINAL DESIGNATION"),
        ("BENCH_DESIG", "BENCHMARK DESIGNATION"), ("ABOVE_AVG", "ABOVE STATE AVG?"), ("HO_REMARKS", "HO REMARKS")]
# 14-Dec-2026 (V64150): STATUS after CLUSTER, then ORIGINAL / BENCHMARK DESIGNATION; ABOVE STATE AVG? and HO REMARKS last,
# after the number columns
END_DIMS = ("ABOVE_AVG", "HO_REMARKS")
BASE_COLS = sorted({c["col"] for c in MEASURES} | {d for d, _l in DIMS}
                   | {"EMP_N", "LAST_REFRESHED", "SAL_MONTH_DT", "TERRITORY_NM", "ZM_NM", "CM_NM"})
LEVELS = collections.OrderedDict([
    ("STATE", ("STATE", "STATE", None)), ("DESIG", ("DESIGNATION", "BENCH_DESIG", None)),
    ("TERRITORY", ("TERRITORY", "TERRITORY", "TERRITORY_NM")), ("ZONE", ("ZONE", "ZONE", "ZM_NM")),
    ("CLUSTER", ("CLUSTER", "CLUSTER", "CM_NM")), ("ST", ("STORE", "ST_CD", "ST_NAME")),
    ("STATUS", ("STATUS", "STATUS", None)), ("ABOVE", ("ABOVE STATE AVG?", "ABOVE_AVG", None)),
    ("EMP", ("EMPLOYEE", "E_CODE", "EMP_NAME"))])


def _catalogue():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append({"id": c["id"], "label": c["label"], "fmt": c["fmt"], "sql": c["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(SAL_MONTH_DT), MAX(SAL_MONTH), MAX(LAST_REFRESHED), COUNT(*) FROM {_SRC}")
    mon, lab, ref, n = rows[0] if rows else (None, None, None, 0)
    if isinstance(mon, str):
        mon = datetime.date.fromisoformat(mon[:10])
    ref = str(ref or "")[:16]
    ready = None
    if n and mon:
        ready = {"run_id": f"{lab} ({ref})", "as_of": str(mon), "status": "OK", "started_at": None, "finished_at": ref,
                 "rows": int(n), "requested_by": None, "build_id": f"{mon}:{ref}:{int(n)}"}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "month": lab,
           "notices": [f"SALARY MONTH {lab} - the previous month, moves on by itself each month. Store employees paid in the month "
                       f"(V2 Parivar HRMS payroll, refreshed {ref}). CTC = gross earning + employer PF + ESIC. Benchmark = average CTC "
                       f"of the month for the same STATE + designation (NAPS / COMMANDO mapped to the base designation, SEC / "
                       f"SECURITY GUARD = SG). Excess = positive gaps only; > 20% HIGHER = the Excel's HO REMARKS."] if ready else []}
    _META.update(at=time.time(), val=val)
    return val


# 14-Dec-2026 (V64150: "use the Retail Operations hierarchy, like the retail app"): territory / zone / cluster and their
# heads from the Retail Ops store hierarchy (see rs_hier); a store not in it shows NOT IN HIERARCHY
RS_SRC = rs_hier.over(_SRC, {"TERRITORY": "TERRITORY", "TERRITORY_NM": "TERRITORY_NM", "ZONE": "ZONE", "ZM_NM": "ZM_NM", "CLUSTER": "CLUSTER", "CM_NM": "CM_NM", "ST_NAME": "ST_NM"})


EXP = Explorer(
    key="hrsalgap", prefix="/api/v1/mis/hr-salary-gap", name="Designation Wise Salary Gap Report", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: RS_SRC,
    source_label="PULSE.HR_SALARY_MONTHLY (V2 Parivar HRMS payroll, previous month) + GOLD.HR_HIER_STORE",
    levels=LEVELS,
    presets={"store": ["STATE", "ST", "DESIG", "EMP"], "product": ["DESIG", "STATE", "EMP"]},
    cfg_table=CFG_TABLE,
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_EMP": "SUM(EMP_N)", "T_ABOVE": "SUM(ABOVE)", "T_GT20": "SUM(GT20)", "T_CTC": "SUM(CTC)",
              "T_BENCH": "SUM(BENCH)", "T_EXCESS": "SUM(EXCESS)"},
    grain=["E_CODE", "ST_CD"],
    first_dims=DIMS,
    unique_grain=False,
    detail_levels=[],
    level_order={"STATE": "1", "DESIG": "1", "TERRITORY": "1", "ZONE": "1", "CLUSTER": "1", "STATUS": "1", "ABOVE": "1"},
    search=["ST", "STATE", "DESIG", "ZONE", "TERRITORY", "CLUSTER", "EMP"], rank_sql="SUM(EXCESS)",
    sort_re=r"^s_excess$", file_stem="DESIGNATION_WISE_SALARY_GAP_REPORT")
_engine_config = EXP.config

# Excel look: blue headings (#DAE3F3), Calibri 8, thin borders; names left; gaps below 0 red, above 0 green fill;
# > 20% HIGHER count bold red
HEAD = {"al": "c", "bg": "#DAE3F3", "fc": "#000000", "b": 1, "wr": 1, "ff": "Calibri", "fs": 8, "bd": "a"}
CELL = {"al": "c", "fc": "#000000", "ff": "Calibri", "fs": 8, "bd": "a"}
LEFT = ("ST_NAME", "EMP_NAME", "ORIG_DESIG", "BENCH_DESIG", "HO_REMARKS")
_SIGN = [{"t": "cell", "op": "lt", "v1": 0, "s": {"bg": "#FF7C80", "fc": "#000000"}},
         {"t": "cell", "op": "gt", "v1": 0, "s": {"bg": "#92D050", "fc": "#000000"}}]
SIGNED = {"s_avg_gap", "s_max_gap", "s_avg_gap_pct", "s_act_vs_bench"}


def _default_formats():
    out = {}
    for d, _l in DIMS:
        out["_d_" + d] = {"head": dict(HEAD), "cell": dict(CELL, **({"al": "l"} if d in LEFT else {}))}
    for c in MEASURES:
        f = {"head": dict(HEAD), "cell": dict(CELL, al="r"), "num": {"dec": 1 if c["fmt"] == "p" else 0, "sep": "in"}}
        if c["id"] in SIGNED:
            f["rules"] = [dict(r, s=dict(r["s"])) for r in _SIGN]
        if c["id"] == "s_gt20":
            f["cell"] = dict(f["cell"], fc="#C00000", b=1)
        out[c["id"]] = f
    return out


def _default_layout():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append(c["id"])
    w = {"_d_SAL_MONTH": 70, "_d_ST_CD": 56, "_d_ST_NAME": 150, "_d_STATE": 96, "_d_E_CODE": 64, "_d_EMP_NAME": 150,
         "_d_ORIG_DESIG": 110, "_d_BENCH_DESIG": 110, "_d_STATUS": 60, "_d_ABOVE_AVG": 60, "_d_HO_REMARKS": 220,
         "_d_ZONE": 52, "_d_TERRITORY": 64, "_d_CLUSTER": 76}
    w.update({c["id"]: 84 for c in MEASURES})
    return {"order": ["_d_" + d for d, _l in DIMS if d not in END_DIMS] + [c["id"] for c in MEASURES]
                     + ["_d_" + d for d in END_DIMS],
            "groups": [{"name": b, "cols": cols} for b, cols in groups.items()],
            "frozen": {"_d_ST_CD": 1, "_d_ST_NAME": 1},
            "widths": w}


def _config(refresh=False):
    """Until an admin saves, the report's blocks, order and colours are the layout (nothing is written); after a save the
    saved keys win and the default colours fill in under them."""
    v = _engine_config(refresh)
    if not v.get("updated_by"):
        v = dict(v, layout=dict(_default_layout(), **(v.get("layout") or {})))
    fm = _default_formats()
    for k, f in (v.get("formats") or {}).items():
        fm[k] = dict(fm.get(k) or {}, **(f or {}))
    return dict(v, formats=fm)


EXP.config = _config
router = EXP.router
