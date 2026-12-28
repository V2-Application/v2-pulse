"""Allocation > ALLOCATION > HR and T_CODE: the team's Excels -> Snowflake V2RETAIL.PULSE.ALC_HR_* / ALC_TCODE_* (28-Dec-2026, V64150: "create two reports
from these excel data inside the Allocation > HR folder, create table in snowflake from these excel data then prepare the reports,
remember each sheet one tab").

  NEW-HIERARCHY-UPDATED-08.06.2026.xlsb   HIERARCHY -> ALC_HR_HIERARCHY, REP -> ALC_HR_HIERARCHY_REP (different columns: a table each)
  TEAMS NEW KRA.xlsx                      its 8 sheets (Planned Blocks + a sheet per person) -> ALC_HR_TEAM_KRA, told apart by SHEET
  FUNCTION-USER-SUPER USER-MASTER - ALLOCATION.xlsx   FUNCTION -> ALC_TCODE_FUNCTION (28-Dec-2026, V64150: "add this excel data to
      snowflake and create v2pulse report inside Allocation > ALLOCATION > T_CODE"). Its hidden sheets are not loaded: INDEX (a cover page)
      and MASTER DATA (a general template, no owners, S.NO = #REF!). HL = the folder the Excel's link opens (its PATH-LOC).

One table column per Excel column (+ ROW_SEQ = the Excel row, SRC_FILE, LAST_REFRESHED); values as in the Excel, blank rows left out,
times as HH:MM. Each table is recreated on a run (grants kept), so a new version of an Excel = run this again, then
load_scm_masters.py --only alc-hr-hierarchy,alc-hr-team-kra,alc-tcode-function --dry-run (the page's columns, in the repo spec).
Reports: /scm-master/<those codes>, filed by deploy/add_alc_excel_reports.sql.

    venv\\Scripts\\python.exe snowflake\\scm-masters\\load_alc_excels.py [--dry-run] [--only ALC_TCODE_FUNCTION]
"""
import os
import sys

import openpyxl
import pyxlsb

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from load_rs_kra import REPO, _txt  # noqa: E402  (same cell -> text rules)

DOWN = r"C:\Users\V64150\Downloads"
HIER_XLSB = os.path.join(DOWN, "NEW-HIERARCHY-UPDATED-08.06.2026.xlsb")
KRA_XLSX = os.path.join(DOWN, "TEAMS NEW KRA.xlsx")
FUNC_XLSX = os.path.join(DOWN, "FUNCTION-USER-SUPER USER-MASTER - ALLOCATION.xlsx")
SCHEMA = "V2RETAIL.PULSE."
NUM = {"SN", "S_NO", "CNT", "VACANT", "BGT", "TIME_HR", "TTL_TIME_HR", "FREQUENCY_DAY", "BUDGETED_QUANTITY"}
DATE = {"PLAN_DATE"}

# sheet -> (table, heading row, first data row, [(Excel column number from 0, its heading there, table column)])
HIER = {
    "HIERARCHY": ("ALC_HR_HIERARCHY", 2, 3, [
        (0, "SN", "SN"), (1, "DEPT", "DEPT"), (2, "SUB-DEPT", "SUB_DEPT"), (3, "DIV", "DIV"), (4, "CATAGOERY /REGION", "CATEGORY_REGION"),
        (5, "NO. OF STORES /SUB DIV", "NO_OF_STORES_SUB_DIV"), (6, "DESIGNATION", "DESIGNATION_ROLE"), (7, "DESIGNATION", "DESIGNATION"),
        (8, "E CODE", "E_CODE"), (9, "NAME", "NAME"), (10, "MAIL-ID", "MAIL_ID"), (11, "CONTACT NO", "CONTACT_NO"),
        (12, "REPORTING TO DIV HEAD", "REPORTING_TO"), (13, "CNT", "CNT"), (14, "VACANT", "VACANT"), (15, "BGT", "BGT"),
        (16, "FUNCTION", "FUNCTION_NAME"), (17, "MAIN KRA OF DEPT", "MAIN_KRA_OF_DEPT"), (18, "MAKERS", "MAKERS"),
        (19, "CHECKERS", "CHECKERS"), (20, "REMARKS", "REMARKS"), (21, "CURR ASSIGNMENT", "CURR_ASSIGNMENT"), (22, "MAIL.ID", "MAIL_ID_2")]),
    "REP": ("ALC_HR_HIERARCHY_REP", 2, 3, [
        (0, "DEPT", "DEPT"), (1, "DESG", "DESG"), (2, "NAME", "NAME"), (3, "KRA", "KRA"), (5, "FREQ", "FREQ"), (6, "TIME (HR)", "TIME_HR"),
        (7, "TIME (HR)", "TTL_TIME_HR"), (8, "REMARKS", "REMARKS")]),
}
KRA_TABLE = "ALC_HR_TEAM_KRA"
KRA_COLS = [("SN", "SN"), ("Date", "PLAN_DATE"), ("Title", "TITLE"), ("Task Type", "TASK_TYPE"), ("Start Time", "START_TIME"),
            ("End Time", "END_TIME"), ("Activity", "ACTIVITY"), ("Location Mode", "LOCATION_MODE"), ("Location", "LOCATION"),
            ("Department", "DEPARTMENT"), ("Sub Department", "SUB_DEPARTMENT"), ("KRA", "KRA"), ("Frequency", "FREQUENCY"),
            ("Frequency Day", "FREQUENCY_DAY"), ("Budgeted Quantity", "BUDGETED_QUANTITY"), ("Description", "DESCRIPTION"),
            ("Remarks", "REMARKS"), ("Status", "STATUS")]

FUNC_TABLE = "ALC_TCODE_FUNCTION"
FUNC_COLS = [("S.NO", "S_NO"), ("LOC", "LOC"), ("Dept", "DEPT"), ("Sub Dept", "SUB_DEPT"), ("Function Name", "FUNCTION_NAME"),
             ("SOP -HL", "SOP_HL"), ("Process Type", "PROCESS_TYPE"), ("Process", "PROCESS"), ("Function ( Activity )", "ACTIVITY"),
             ("PATH-LOC", "PATH_LOC"), ("HL", "HL"), ("APP", "APP"), ("T_Code", "T_CODE"), ("Owner", "OWNER"), ("2nd Owner", "OWNER_2"),
             ("Super Owner", "SUPER_OWNER"), ("Penelty", "PENALTY"), ("PRIO RITY", "PRIORITY"),
             ("DESCRIPTION / GAP SCENARIO", "DESCRIPTION"), ("Remarks", "REMARKS")]   # sheet columns B..U, headings in row 6


def _time(v):
    """'08:30:00' typed as text in some cells, a real time in others: both HH:MM."""
    s = _txt(v)
    return s[:5] if s and len(s) == 8 and s[2] == s[5] == ":" else s


def read_hierarchy(path):
    out = {}
    with pyxlsb.open_workbook(path) as wb:
        if set(wb.sheets) != set(HIER):
            raise SystemExit("%s: sheets %s, expected %s" % (path, wb.sheets, list(HIER)))
        for name, (table, hdr, first, cols) in HIER.items():
            with wb.get_sheet(name) as sh:
                rows = {r[0].r + 1: {c.c: c.v for c in r} for r in sh.rows() if r}
            for i, h, _c in cols:
                got = " ".join(str(rows[hdr].get(i) or "").split())
                if got != h:
                    raise SystemExit("%s / %s: column %d is %r, expected %r" % (path, name, i + 1, got, h))
            data = [[n] + [_txt(rows[n].get(i)) for i, _h, _c in cols] for n in sorted(rows) if n >= first]
            out[table] = ([c for _i, _h, c in cols], [r for r in data if any(r[1:])], "sheet %s" % name)
    return out


def read_kra(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    rows = []
    for ws in wb:
        hdr = [_txt(c.value) for c in ws[1]]
        extra = [h for h in hdr if h and h not in dict(KRA_COLS)]
        if extra:
            raise SystemExit("%s / %s: columns not known: %s" % (path, ws.title, extra))
        at = {h: i for i, h in enumerate(hdr)}
        for n, r in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            vals = [(_time if h.endswith("Time") else _txt)(r[at[h]]) if h in at else None for h, _c in KRA_COLS]
            if any(vals):
                rows.append([ws.title.strip().upper(), n] + vals)
    return {KRA_TABLE: (["SHEET"] + [c for _h, c in KRA_COLS], [[r[1], r[0]] + r[2:] for r in rows],
                        "sheets %s" % ", ".join(ws.title for ws in wb))}


def read_function(path):
    ws = openpyxl.load_workbook(path, data_only=True)["FUNCTION"]
    got = [" ".join(str(c.value or "").split()) for c in ws[6]][1:21]
    if got != [h for h, _c in FUNC_COLS]:
        raise SystemExit("%s / FUNCTION: headings changed: %s" % (path, got))
    hl, src = [c for _h, c in FUNC_COLS].index("HL"), [c for _h, c in FUNC_COLS].index("PATH_LOC")
    rows = []
    for n, r in enumerate(ws.iter_rows(min_row=7, min_col=2, max_col=21, values_only=True), start=7):
        v = [_txt(x) for x in r]
        if v[0]:   # a numbered line; the lines between two functions are blank (row 20: only Dept / Sub Dept)
            v[hl] = v[src] if v[hl] else None   # =HYPERLINK(PATH-LOC, "HL")
            rows.append([n] + v)
    return {FUNC_TABLE: ([c for _h, c in FUNC_COLS], rows, "sheet FUNCTION")}


def load(cur, table, cols, rows, src, what):
    typ = {c: "FLOAT" if c in NUM else "DATE" if c in DATE else "VARCHAR" for c in cols}
    for r in rows:   # nothing may be lost on the way: a number column holds only numbers
        for c, v in zip(cols, r[1:]):
            if c in NUM and v is not None:
                float(v)
    cur.execute("CREATE OR REPLACE TABLE %s%s COPY GRANTS (ROW_SEQ NUMBER, %s, SRC_FILE VARCHAR, LAST_REFRESHED TIMESTAMP_NTZ) COMMENT = '%s'"
                % (SCHEMA, table, ", ".join("%s %s" % (c, typ[c]) for c in cols),
                   ("V2Pulse Allocation > ALLOCATION > HR / T_CODE: %s of %s. Loaded by snowflake/scm-masters/load_alc_excels.py" % (what, src)).replace("'", "''")))
    cur.execute("GRANT SELECT ON TABLE %s%s TO ROLE PULSE_SVC_ROLE" % (SCHEMA, table))
    cast = {"FLOAT": "TRY_TO_DOUBLE(column%d::VARCHAR)", "DATE": "TRY_TO_DATE(column%d::VARCHAR)", "VARCHAR": "column%d::VARCHAR"}
    sel = ", ".join(["column1"] + [cast[typ[c]] % (k + 2) for k, c in enumerate(cols)])
    vals = ", ".join(["(%s)" % ", ".join(["%s"] * (len(cols) + 1))] * len(rows))
    cur.execute("INSERT INTO %s%s (ROW_SEQ, %s, SRC_FILE, LAST_REFRESHED) SELECT %s, %%s, "
                "CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ FROM VALUES %s"
                % (SCHEMA, table, ", ".join(cols), sel, vals), [src] + [x for r in rows for x in r])
    # read back: every cell as it was in the Excel
    cur.execute("SELECT ROW_SEQ, %s FROM %s%s ORDER BY %s" % (", ".join(cols), SCHEMA, table, "SHEET, ROW_SEQ" if "SHEET" in cols else "ROW_SEQ"))
    want = sorted(rows, key=lambda r: (r[1], r[0])) if "SHEET" in cols else rows
    same = [[g[0]] + [_txt(x) for x in g[1:]] for g in cur.fetchall()] == [[r[0]] + [_txt(float(v)) if c in NUM and v is not None else v
                                                                          for c, v in zip(cols, r[1:])] for r in want]
    print("%s%s: %d rows, %s" % (SCHEMA, table, len(rows), "every cell = Excel" if same else "!! DIFFERENT FROM THE EXCEL"))


def main(dry, only=""):
    todo = [(HIER_XLSB, read_hierarchy), (KRA_XLSX, read_kra), (FUNC_XLSX, read_function)]
    todo = [(p, {t: v for t, v in rd(p).items() if only in ("", t)}) for p, rd in todo]
    if dry:
        for path, tabs in todo:
            for t, (cols, rows, what) in tabs.items():
                print(os.path.basename(path), t, len(rows), "rows", len(cols), "cols", what)
        return
    sys.path.insert(0, REPO)
    from pulse.data.snowflake import connect
    con = connect(profile="mis", warehouse="read", tag={"module": "alc-excel-load"})
    cur = con.cursor()
    for path, tabs in todo:
        for t, (cols, rows, what) in tabs.items():
            load(cur, t, cols, rows, os.path.basename(path), what)
    con.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main("--dry-run" in sys.argv, sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else "")
