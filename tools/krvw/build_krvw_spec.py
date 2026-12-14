"""Build pulse/modules/krvw_spec.json and deploy/krvw_build.sql for NEW-KARMA REVIEW-RPT (14-Dec-2026).

User's ask (Rohit Singh, V55619): the NEW-KARMA REVIEW-RPT-<date>.xlsb workbook "as it is" in SCM > RDC-OPS > 10 COMMANDMENTS >
YES/NO, "same format and colour", data synced daily from Snowflake at 08:00 IST. So unlike DAY-WISE RXL (dwrxlx, uploaded workbook)
the layout comes from the workbook and the DATA from Snowflake:

  HO-DEPT-SUMMARY  PULSE.KRVW_SUMMARY  department rows of the HO (LOC RH01) employees, the workbook's COUNTIFS rebuilt in SQL
  Employee Report  PULSE.KRVW_EMP      PULSE.V_BI_KARMA_REVIEW (SP_BUILD_KARMA_REVIEW_EMP, the workbook's own employee list), latest date
  Detailed Report  PULSE.KRVW_DETAIL   PULSE.KYND_DETAIL (KARMA.YES_NO_REPORT) of those employees, 1st of the month to the report date

This script reads the LAYOUT once from a copy of the workbook saved as .xlsx (openpyxl cannot read .xlsb styles): header texts,
grouped headings, header fills and the columns Excel hides. The column map below (COLS) is the single source of both outputs, so
the spec's C-columns and the SQL's C-columns always line up. The workbook's narrow yellow spacer columns (M, R, AB, AF, AI, AM, AQ)
are left out; so are the columns Snowflake has no data for (see SKIPPED).

Usage (repo only, not deployed):
    python tools/krvw/build_krvw_spec.py <workbook.xlsx>
Re-run when the workbook's columns or colours change, then redeploy the spec and re-run deploy/krvw_build.sql.
"""
import importlib.util
import json
import os
import sys

import openpyxl

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_b = importlib.util.spec_from_file_location("dwrxl", os.path.join(ROOT, "tools", "dwrxl", "build_dwrxl_spec.py"))
dwrxl = importlib.util.module_from_spec(_b)
_b.loader.exec_module(dwrxl)   # theme_colors / color: Excel theme + tint -> #RRGGBB, as for DAY-WISE RXL

# (Excel column, name, [group cells], fmt, dp, SQL expression). A group cell is the heading cell above the column (its text and
# fill are read from the workbook); name None = the header cell's own text. dp = decimals as in Excel (pct 0 = "0%").
R = "r."   # alias of PULSE.V_BI_KARMA_REVIEW in the Employee Report select
D = "d."   # alias of PULSE.KYND_DETAIL in the Detailed Report select


def hm(x):
    """Hours as Excel's h:mm text (the workbook shows Y/N hours as times)."""
    return ("iff(%s is null, null, to_varchar(floor(%s)) || ':' || lpad(to_varchar(round(mod(%s * 60, 60))), 2, '0'))" % (x, x, x))


def ratio(a, b):
    return "iff(coalesce(%s, 0) = 0, null, %s / %s)" % (b, a, b)


SHEETS = [
    dict(key="SUMMARY", sheet="HO-DEPT-SUMMARY", kind="one", title="Karma Review - HO-DEPT-SUMMARY", hdr=4, rows=200,
         group_cell="A2", cols=[
             ("A", None, [], "text", None, "DEPT"),
             ("B", "TOTAL EMP", [], "num", None, "sum(EMP_CNT)"),
             ("C", None, [], "num", None, "sum(FILLED)"),
             ("D", None, [], "num", None, "sum(NOT_FILLED)"),
             ("E", "ON LEAVE", [], "num", None, "sum(ON_LEAVE)"),
             ("F", None, [], "num", None, "sum(LE_5_HRS)"),
             ("G", ">5 HRS (Active)", [], "num", None, "sum(GT_5_HRS)"),
             ("H", None, [], "num", None, "sum(NO_TASK_RAISED)"),
             ("I", "TASKS RAISED TD (AI)", [], "num", None, "sum(TASKS_RAISED_TD_PRESENT)"),
             ("J", None, [], "pct", 0, ratio("sum(FILLED)", "(sum(EMP_CNT) - sum(ON_LEAVE))")),
             ("K", "FILL RATE% (OF ALL)", [], "pct", 0, ratio("sum(FILLED)", "sum(EMP_CNT)")),
         ]),
    dict(key="EMP", sheet="Employee Report", kind="detail", title="Karma Review - Employee Report", hdr=4, rows=2000, cols=[
        ("A", "E-CODE", [], "text", None, R + "E_CODE"),
        ("B", "Emp Name", [], "text", None, R + "EMP_NAME"),
        ("C", "DEPT", [], "text", None, R + "DEPT"),
        ("D", "SUB-DEPT-1", [], "text", None, R + "SUB_DEPT_1"),
        ("E", "SUB-DEPT-2", [], "text", None, R + "SUB_DEPT_2"),
        ("F", "SUB-DEPT-3", [], "text", None, R + "SUB_DEPT_3"),
        ("G", "LOC", [], "text", None, R + "LOC"),
        ("H", "DESG", [], "text", None, R + "DESG"),
        ("J", "Project name", [], "text", None, R + "PROJECT_NAMES"),
        ("K", "RPT-MANAGER", [], "text", None, R + "RPT_MANAGER"),
        ("O", None, ["N4"], "text", None, R + "YN_HRS_TEXT"),
        ("P", None, ["N4"], "text", None, hm(R + "YN_HRS_L7D")),
        ("Q", None, ["N4"], "text", None, hm(R + "YN_HRS_L30D")),
        ("S", None, ["S4", "S5"], "num", None, R + "MC_BGT_1D"),
        ("T", None, ["S4", "S5"], "num", None, R + "MC_ACT_1D"),
        ("U", None, ["S4", "S5"], "pct", 0, ratio(R + "MC_ACT_1D", R + "MC_BGT_1D")),
        ("V", None, ["S4", "V5"], "num", None, R + "MC_BGT_7D"),
        ("W", None, ["S4", "V5"], "num", None, R + "MC_ACT_7D"),
        ("X", None, ["S4", "V5"], "pct", 0, ratio(R + "MC_ACT_7D", R + "MC_BGT_7D")),
        ("Y", None, ["S4", "Y5"], "num", None, R + "MC_BGT_30D"),
        ("Z", None, ["S4", "Y5"], "num", None, R + "MC_ACT_30D"),
        ("AA", None, ["S4", "Y5"], "pct", 0, ratio(R + "MC_ACT_30D", R + "MC_BGT_30D")),
        ("AC", "L7D", ["AC4"], "num", None, R + "EFF_DAYS_L7D"),
        ("AD", None, ["AC4"], "num", None, R + "L7D_FILL_COUNT"),
        ("AE", None, ["AC4"], "pct", 0, ratio(R + "L7D_FILL_COUNT", R + "EFF_DAYS_L7D")),
        ("AG", "OVER AGEING", ["AG4"], "num", None, R + "PENDING_OVER_AGEING"),
        ("AH", None, ["AG4"], "num", None, R + "PENDING"),
        ("AJ", None, ["AJ4"], "num", None, R + "TASK_RAISED_TD"),
        ("AK", None, ["AJ4"], "num", None, R + "TASK_RAISED_L7D"),
        ("AL", None, ["AJ4"], "num", None, R + "TASK_RAISED_L30D"),
        ("AN", None, ["AN4"], "num", None, R + "TASK_COMPLETED_TD"),
        ("AO", None, ["AN4"], "num", None, R + "TASK_COMPLETED_L7D"),
        ("AP", None, ["AN4"], "num", None, R + "TASK_COMPLETED_L30D"),
        ("AR", None, ["AR4"], "num", None, R + "TASK_DELEGATED_TD"),
        ("AS", None, ["AR4"], "num", None, R + "TASK_DELEGATED_L7D"),
        ("AT", None, ["AR4"], "num", None, R + "TASK_DELEGATED_L30D"),
    ]),
    dict(key="DETAIL", sheet="Detailed Report", kind="detail", title="Karma Review - Detailed Report (YN-EMP WISE-DETAIL)", hdr=4,
         rows=60000, cols=[
             ("A", None, [], "text", None, D + "C003"),
             ("B", None, [], "text", None, D + "C004"),
             ("C", None, [], "text", None, D + "C005"),
             ("D", None, [], "text", None, D + "C006"),
             ("E", None, [], "text", None, D + "C002"),
             ("F", None, [], "text", None, D + "C007"),
             ("G", None, [], "text", None, D + "C009"),
             ("H", None, [], "text", None, D + "C008"),
             ("I", None, [], "text", None, D + "C011"),
             ("J", None, [], "text", None, D + "C010"),
             ("K", None, [], "date", None, D + "C001"),
             ("L", None, [], "text", None, D + "C012"),
             ("N", None, [], "text", None, D + "C013"),
             ("O", None, [], "text", None, D + "C014"),
             ("P", None, [], "text", None, D + "C015"),
             ("Q", None, [], "text", None, D + "C016"),
             ("R", None, [], "text", None, D + "C018"),
             ("S", None, [], "text", None, D + "C020"),
             ("T", None, [], "text", None, D + "C021"),
             ("U", None, [], "text", None, D + "C022"),
             ("V", None, [], "text", None, D + "C024"),
             ("W", None, [], "num", None, "try_to_double(to_varchar(%sC017))" % D),
             ("X", None, [], "num", None, "try_to_double(to_varchar(%sC023))" % D),
             ("Y", None, [], "text", None, D + "C025"),
             ("Z", None, [], "text", None, D + "C028"),
             ("AA", None, [], "num", None, D + "C029"),
             ("AB", None, [], "num", None, D + "C030"),
         ]),
]
SKIPPED = {   # workbook columns with no Snowflake source: left out of the page (all but TASK-TYPE are hidden in the workbook too)
    "Employee Report": {"I": "Projects (count)", "L": "RPT-MANAGER-ECODE", "N": "YES/NO HRS TD"},
    "Detailed Report": {"M": "TASK-TYPE (not in PULSE.KYND_DETAIL)"},
}


def build(xlsx):
    wb = openpyxl.load_workbook(xlsx)
    theme = dwrxl.theme_colors(wb)

    def fill(ws, ref):
        c = ws[ref]
        return "#" + dwrxl.color(c.fill.fgColor, theme).lstrip("#") if c.fill and c.fill.fill_type == "solid" else None

    def text(ws, ref):
        return " ".join(str(ws[ref].value or "").split())

    hidden = {}
    spec = {"source": "Karma app via Snowflake (PULSE.V_BI_KARMA_REVIEW + PULSE.KYND_DETAIL), rebuilt daily 08:00 IST",
            "loaded_at": "", "meta_table": "KRVW_META", "xlsx": {"tot": "#ADB9CA"}, "sheets": []}
    for sh in SHEETS:
        ws = wb[sh["sheet"]]
        hidden[sh["sheet"]] = {k for k, d in ws.column_dimensions.items() if d.hidden}
        cols = []
        for i, (x, name, groups, f, dp, _) in enumerate(sh["cols"], 1):
            ref = "%s%d" % (x, sh["hdr"] + (2 if sh["key"] == "EMP" and len(groups) == 2 else 1 if groups else 0))
            if sh["key"] == "EMP" and not groups:
                ref = "%s%d" % (x, sh["hdr"])
            c = {"col": "C%03d" % i, "groups": [text(ws, g) for g in groups], "name": name or text(ws, ref), "fmt": f}
            if sh.get("group_cell"):
                c["groups"] = [text(ws, sh["group_cell"])] + c["groups"]
                c["gbg"] = [fill(ws, sh["group_cell"])]
            elif groups:
                c["gbg"] = [fill(ws, g) for g in groups]
            bg = fill(ws, ref) or fill(ws, "%s%d" % (x, sh["hdr"]))
            if bg:
                c["bg"] = bg
            if dp is not None:
                c["dp"] = dp
            if x in hidden[sh["sheet"]]:
                c["xhide"] = True
            cols.append(c)
        depth = max(len(c["groups"]) for c in cols) + 1
        spec["sheets"].append({"key": sh["key"], "sheet": sh["sheet"], "kind": sh["kind"], "title": sh["title"],
                               "table": "KRVW_" + sh["key"], "depth": depth, "store_col": None, "rows": sh["rows"], "group": "",
                               "export": True, "columns": cols})
    return spec


def sql():
    """deploy/krvw_build.sql: tables (live + dated _H), the build procedure and the 08:00 IST task."""
    out = ["""-- NEW-KARMA REVIEW-RPT as it is (SCM > RDC-OPS > 10 COMMANDMENTS > YES/NO), V2Pulse page /karma-review-report.
-- Generated by tools/krvw/build_krvw_spec.py - edit the column map there, not here.
-- Run as DATA_PLATFORM_ADMIN (owner of V2RETAIL.PULSE). Run the SELECT parts with LIMIT first.
-- Sources: PULSE.V_BI_KARMA_REVIEW (task PULSE.TASK_BUILD_KARMA_REVIEW_EMP, 06:00 / 12:00 IST) and PULSE.KYND_DETAIL
-- (KARMA.YES_NO_REPORT, Karma sync ~04:00 IST). AS_OF = the employee report's latest REPORT_DATE.
use role DATA_PLATFORM_ADMIN;
"""]
    for sh in SHEETS:
        cs = ", ".join("C%03d %s" % (i, "date" if c[3] == "date" else "float" if c[3] in ("num", "pct") else "varchar")
                       for i, c in enumerate(sh["cols"], 1))
        t = "V2RETAIL.PULSE.KRVW_" + sh["key"]
        out.append("create table if not exists %s (ROW_NO number(10,0), %s);" % (t, cs))
        out.append("create table if not exists %s_H (AS_OF date, ROW_NO number(10,0), %s);" % (t, cs))
    out.append("create table if not exists V2RETAIL.PULSE.KRVW_META (AS_OF date, MTD_FROM date, MTD_DAYS number(4,0), BUILT_AT timestamp_ntz);")
    out.append("create table if not exists V2RETAIL.PULSE.KRVW_META_H (AS_OF date, MTD_FROM date, MTD_DAYS number(4,0), BUILT_AT timestamp_ntz);")

    def sel(sh):
        return ", ".join("%s C%03d" % (c[5], i) for i, c in enumerate(sh["cols"], 1))
    summ, emp, det = SHEETS
    n = len(summ["cols"])
    body = """
create or replace procedure V2RETAIL.PULSE.SP_KRVW_BUILD()
returns varchar
language sql
comment = 'NEW-KARMA REVIEW-RPT as it is (V2Pulse /karma-review-report): KRVW_SUMMARY / EMP / DETAIL for the latest Karma review date.'
execute as owner
as
$$
declare
  rd date;
  mf date;
  n_emp integer;
  n_det integer;
begin
  select max(REPORT_DATE) into :rd from V2RETAIL.PULSE.V_BI_KARMA_REVIEW;
  if (rd is null) then
    return 'no Karma review rows - nothing built';
  end if;
  mf := date_trunc('month', :rd);
  begin transaction;
  delete from V2RETAIL.PULSE.KRVW_EMP;
  insert into V2RETAIL.PULSE.KRVW_EMP
    select row_number() over (order by r.DEPT, r.SUB_DEPT_1, r.EMP_NAME, r.E_CODE), {emp}
    from V2RETAIL.PULSE.V_BI_KARMA_REVIEW r where r.REPORT_DATE = :rd;
  n_emp := sqlrowcount;
  delete from V2RETAIL.PULSE.KRVW_SUMMARY;
  insert into V2RETAIL.PULSE.KRVW_SUMMARY
    select row_number() over (order by iff(DEPT = 'TOTAL', 0, 1), lower(DEPT)), * from (
      select 'TOTAL' DEPT, {summ_tot}
      from V2RETAIL.PULSE.V_BI_KARMA_REVIEW where REPORT_DATE = :rd and LOC = 'RH01'
      union all
      select {summ}
      from V2RETAIL.PULSE.V_BI_KARMA_REVIEW where REPORT_DATE = :rd and LOC = 'RH01' group by DEPT);
  delete from V2RETAIL.PULSE.KRVW_DETAIL;
  insert into V2RETAIL.PULSE.KRVW_DETAIL
    select row_number() over (order by d.C001 desc, d.C003, d.C009, d.C020), {det}
    from V2RETAIL.PULSE.KYND_DETAIL d
    where d.C001 between :mf and :rd
      and upper(trim(d.C008)) in (select upper(trim(E_CODE)) from V2RETAIL.PULSE.V_BI_KARMA_REVIEW where REPORT_DATE = :rd);
  n_det := sqlrowcount;
  delete from V2RETAIL.PULSE.KRVW_META;
  insert into V2RETAIL.PULSE.KRVW_META select :rd, :mf, datediff('day', :mf, :rd) + 1, current_timestamp()::timestamp_ntz;
  -- dated copies for the page's date picker (62 days kept)
  delete from V2RETAIL.PULSE.KRVW_SUMMARY_H where AS_OF = :rd or AS_OF < dateadd('day', -62, :rd);
  insert into V2RETAIL.PULSE.KRVW_SUMMARY_H select :rd, * from V2RETAIL.PULSE.KRVW_SUMMARY;
  delete from V2RETAIL.PULSE.KRVW_EMP_H where AS_OF = :rd or AS_OF < dateadd('day', -62, :rd);
  insert into V2RETAIL.PULSE.KRVW_EMP_H select :rd, * from V2RETAIL.PULSE.KRVW_EMP;
  delete from V2RETAIL.PULSE.KRVW_DETAIL_H where AS_OF = :rd or AS_OF < dateadd('day', -62, :rd);
  insert into V2RETAIL.PULSE.KRVW_DETAIL_H select :rd, * from V2RETAIL.PULSE.KRVW_DETAIL;
  delete from V2RETAIL.PULSE.KRVW_META_H where AS_OF = :rd or AS_OF < dateadd('day', -62, :rd);
  insert into V2RETAIL.PULSE.KRVW_META_H select * from V2RETAIL.PULSE.KRVW_META;
  commit;
  return 'report date ' || rd || ' | employees ' || n_emp || ' | detail lines ' || n_det;
end;
$$
;
""".format(emp=sel(emp), det=sel(det),
           summ=", ".join("%s C%03d" % (c[5], i) for i, c in enumerate(summ["cols"], 1)),
           summ_tot=", ".join("%s C%03d" % (c[5], i) for i, c in enumerate(summ["cols"], 1) if i > 1))
    out.append(body)
    tabs = ["KRVW_%s%s" % (s["key"], h) for s in SHEETS for h in ("", "_H")] + ["KRVW_META", "KRVW_META_H"]
    out.append("\n".join("grant select on table V2RETAIL.PULSE.%s to role PULSE_SVC_ROLE;" % t for t in tabs))
    out.append("""
-- Daily at 08:00 IST (user's ask, 14-Dec-2026), after TASK_BUILD_KARMA_REVIEW_EMP (06:00). NOTE: the V2Pulse schedule rule is
-- "every report rebuilt before 07:30 IST"; 08:00 was asked for explicitly - confirm with the V2Pulse owner before resuming.
create or replace task V2RETAIL.PULSE.TASK_KRVW_DAILY
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 0 8 * * * Asia/Kolkata'
  comment = 'NEW-KARMA REVIEW-RPT as it is (V2Pulse /karma-review-report): PULSE.SP_KRVW_BUILD()'
as call V2RETAIL.PULSE.SP_KRVW_BUILD();
alter task V2RETAIL.PULSE.TASK_KRVW_DAILY resume;
-- first build now (only with the user's OK - V2Pulse rule: no rebuilds unless asked): call V2RETAIL.PULSE.SP_KRVW_BUILD();
""")
    return "\n".join(out)


if __name__ == "__main__":
    s = build(sys.argv[1])
    with open(os.path.join(ROOT, "pulse", "modules", "krvw_spec.json"), "w", encoding="utf-8") as fh:
        json.dump(s, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(ROOT, "deploy", "krvw_build.sql"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(sql())
    for sh in s["sheets"]:
        print(sh["key"], len(sh["columns"]), "columns, depth", sh["depth"])
    print("skipped:", SKIPPED)
