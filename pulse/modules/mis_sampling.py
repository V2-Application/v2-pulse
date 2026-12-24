"""SAMPLING PRODUCTIVITY - ONE LINER (24-Dec-2026, user: "SAMPLING PRODUCTIVITY REPORT IN PULSE.xlsx ... we will be making the pulse
report for this and also one liner report") - B&M > PRODUCT DEVELOPMENT (24-Dec-2026: moved from PO COMT > PP). The workbook's ONE LINER sheet, page
/mis/sampling-oneliner (mis_ui/pages/sampling-oneliner.js), shown inside its report page.

GRID     one row per PROCESS x MP NAME for the month: BGT MONTHLY TGT (sum of the daily BGT), ACT DONE QTY, EFF % (ACT / BGT x 100,
         blank when BGT is 0), then DAYS entered and STYLES DONE; a TOTAL row on top whose EFF % is the ratio of the totals.
FILTERS  MONTH (default the current month, IST) and PROCESS. Excel: the same table.
DATA     PULSE.V_SRM_SAMPLING_ONE_LINER (month x process x MP over BRONZE.SRM_SAMPLING_PRODUCTIVITY = the SRM portal's
         sampling_productivity table, pushed by edge function push-srm-reports-to-snowflake lane `sampling` at 07:30 / 10:30 /
         13:30 / 16:30 IST; snowflake/sampling-productivity/). A few hundred rows read once every 5 minutes; the filters are applied
         in memory. The table may be empty (SRM data entry goes live later): the page then shows an empty month, no error.
LIBRARY  B&M > PRODUCT DEVELOPMENT (was PO COMT > PP) > "SAMPLING PRODUCTIVITY - ONE LINER" and "SAMPLING PRODUCTIVITY - DETAIL" (mis_sampling_explorers), seed() below.
"""
import datetime
import io
import threading
import time

from fastapi import APIRouter, Depends, Response

from ..iam.context import Ctx
from ..web import require
from .mis_explorer_engine import make_reader

SRC = "V2RETAIL.PULSE.V_SRM_SAMPLING_ONE_LINER"
API = "/api/v1/mis/sampling-oneliner"
router = APIRouter(prefix=API)
_read, _connect = make_reader("mis-sampling-oneliner")
_LOCK = threading.Lock()
_CACHE = {"at": 0.0, "val": None}
TTL = 300
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

# LOADED_AT is the push's current_timestamp()::timestamp_ntz = Snowflake session time (America/Los_Angeles)
ROWS_SQL = f"""SELECT ENTRY_MONTH, COALESCE(NULLIF(UPPER(TRIM(PROCESS)), ''), 'NOT GIVEN') AS PROCESS,
       COALESCE(NULLIF(UPPER(TRIM(MP_NAME)), ''), 'NOT GIVEN') AS MP_NAME, DAYS, BGT_MONTHLY_TGT, ACT_DONE_QTY, STYLES_DONE,
       TO_VARCHAR(CONVERT_TIMEZONE('America/Los_Angeles', 'Asia/Kolkata', LOADED_AT), 'YYYY-MM-DD HH24:MI') AS LOADED
FROM {SRC}"""


def _month_now():
    return datetime.datetime.now(IST).strftime("%Y-%m")


def _load():
    with _LOCK:
        if _CACHE["val"] is not None and time.time() - _CACHE["at"] < TTL:
            return _CACHE["val"]
        names, raw = _read(ROWS_SQL)
        rows = [dict(zip(names, r)) for r in raw]
        loaded = max((r["LOADED"] for r in rows if r.get("LOADED")), default="")
        val = {"rows": rows, "loaded": loaded}
        _CACHE.update(at=time.time(), val=val)
        return val


def _f(v):
    return float(v or 0)


def _eff(act, bgt):
    return round(act * 100 / bgt, 2) if bgt else None


def _line(rs, **kw):
    bgt, act = sum(_f(r["BGT_MONTHLY_TGT"]) for r in rs), sum(_f(r["ACT_DONE_QTY"]) for r in rs)
    return dict(kw, bgt=round(bgt, 2), act=round(act, 2), eff=_eff(act, bgt), days=int(sum(_f(r["DAYS"]) for r in rs)),
                styles=int(sum(_f(r["STYLES_DONE"]) for r in rs)))


def _month_label(ym):
    try:
        return datetime.date.fromisoformat(ym + "-01").strftime("%b-%Y").upper()
    except ValueError:
        return ym


def build(month="", process=""):
    data = _load()
    now = _month_now()
    month = month if month and len(month) == 7 else now
    procs = {x for x in (process or "").split("|") if x}
    mrows = [r for r in data["rows"] if r.get("ENTRY_MONTH") == month]
    rows = [r for r in mrows if not procs or r["PROCESS"] in procs]
    rows.sort(key=lambda r: (r["PROCESS"], r["MP_NAME"]))
    grid = [_line(rows, lvl="total", process="TOTAL", mp="")]
    grid += [_line([r], lvl="mp", process=r["PROCESS"], mp=r["MP_NAME"]) for r in rows]
    months = sorted({r["ENTRY_MONTH"] for r in data["rows"] if r.get("ENTRY_MONTH")} | {now, month}, reverse=True)
    return {"month": month, "month_label": _month_label(month), "current": now, "loaded": data["loaded"], "grid": grid,
            "filters": {"month": month, "process": process},
            "options": {"month": [{"v": m, "t": _month_label(m)} for m in months],
                        "process": sorted({r["PROCESS"] for r in mrows})}}


@router.get("")
def oneliner(month: str = "", process: str = "", refresh: int = 0, ctx: Ctx = Depends(require("mis.view"))):
    if refresh:
        _CACHE["at"] = 0.0
    return build(month, process)


def _xlsx(rep):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    thin = Side(style="thin", color="000000")
    bd = Border(left=thin, right=thin, top=thin, bottom=thin)
    fill = lambda c: PatternFill("solid", fgColor=c)   # noqa: E731
    hf, hb = Font(name="Calibri", size=9, bold=True), Font(name="Calibri", size=9)
    ctr = Alignment(horizontal="center", vertical="center", wrap_text=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "ONE LINER"
    pr = rep["filters"]["process"] or "all"
    ws.append([f"SAMPLING PRODUCTIVITY - ONE LINER - {rep['month_label']} - PROCESS: {pr} - SRM copied {rep['loaded'] or '-'} IST"])
    ws.cell(1, 1).font = Font(name="Calibri", size=11, bold=True)
    heads = [("PROCESS", 22), ("MP NAME", 26), ("BGT MONTHLY TGT", 12), ("ACT DONE QTY", 12), ("EFF %", 9), ("DAYS", 7),
             ("STYLES DONE", 9)]
    for ci, (h, w) in enumerate(heads, 1):
        c = ws.cell(3, ci, h)
        c.font, c.alignment, c.border = hf, ctr, bd
        c.fill = fill("FFFF00" if ci <= 5 else "DDEBF7")
        ws.column_dimensions[get_column_letter(ci)].width = w
    for ri, g in enumerate(rep["grid"], 4):
        vals = [g["process"], g["mp"], g["bgt"], g["act"], None if g["eff"] is None else g["eff"] / 100, g["days"], g["styles"]]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(ri, ci, v)
            c.border, c.font = bd, hf if g["lvl"] == "total" else hb
            c.alignment = Alignment(horizontal="left" if ci <= 2 else "right", vertical="center")
            if ci == 5:
                c.number_format = "0.00%"
            elif ci > 2:
                c.number_format = "#,##,##0"
            if g["lvl"] == "total":
                c.fill = fill("FCE4D6")
    ws.freeze_panes = "C4"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@router.get("/xlsx")
def oneliner_xlsx(month: str = "", process: str = "", ctx: Ctx = Depends(require("mis.view"))):
    rep = build(month, process)
    name = f"SAMPLING_PRODUCTIVITY_ONE_LINER_{rep['month']}.xlsx"
    return Response(_xlsx(rep), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


# ---- library: B&M > PRODUCT DEVELOPMENT - two links. 24-Dec-2026 (user: "These two reports needs to be made in the bnm pd only not
# in PO com, just move them"): first filed in PO COMT > PP; seed() now takes them out of every other folder.
PD_FOLDER = "b8cc0b1a-f789-466d-9121-75b8d0ba3565"   # B&M (dept:SOURCING) > PRODUCT DEVELOPMENT, as pd_style_photo / pd_insp_pic
REPORTS = [
    ("sampling-productivity-one-liner", "SAMPLING PRODUCTIVITY - ONE LINER", "/mis/sampling-oneliner", "report_one", 12,
     "Sampling productivity for the month, one row per process x MP name: BGT MONTHLY TGT, ACT DONE QTY, EFF %, days entered and "
     "styles done, with a TOTAL row - filters MONTH (current month by default) and PROCESS, Excel. Data: SRM portal Sampling "
     "Productivity entries (BRONZE.SRM_SAMPLING_PRODUCTIVITY), copied to Snowflake at 07:30 / 10:30 / 13:30 / 16:30 IST.",
     ["Sampling", "SRM", "Productivity", "One liner"]),
    ("sampling-productivity-detail", "SAMPLING PRODUCTIVITY - DETAIL", "/mis/sampling-report", "report_detail", 14,
     "Process wise / MP wise daily productivity (the DETAIL SHEET): date, process, MP name, BGT DONE, ACT DONE QTY, EFF %, remarks "
     "of eff and STYLE 1..25 (a style links to its photo) - tabs THIS MONTH / LAST MONTH / ALL MONTHS, filters, presets, TOTAL / "
     "SUB TOTAL and Excel. Data: SRM portal Sampling Productivity entries, copied to Snowflake at 07:30 / 10:30 / 13:30 / 16:30 IST.",
     ["Sampling", "SRM", "Productivity", "Excel"]),
]


def seed(cur):
    import os
    # a local run on the live database (PULSE_SKIP_DEPLOY_FOLDERS=1, see pulse/seed.py) must not file the cards before the
    # server has the pages - they appear when the deployed server starts
    if (os.environ.get("PULSE_SKIP_DEPLOY_FOLDERS") or "").strip() == "1":
        return
    cur.execute("select id from nav.folder where id = %s and not is_archived", (PD_FOLDER,))
    f = cur.fetchone()
    if not f:
        cur.execute("select id from nav.folder where tree = 'dept:SOURCING' and section = 'reports' and parent_id is null"
                    " and name = 'PRODUCT DEVELOPMENT' and not is_archived order by sort_order limit 1")
        f = cur.fetchone()
    if not f:
        return
    for code, name, url, matrix, sort, desc, tags in REPORTS:
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                    " values (%s, %s, %s, 'department', 'SOURCING', 'Data Platform', 'link', %s, %s, %s)"
                    " on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url,"
                    " matrix = excluded.matrix returning id", (code, name, desc, url, tags, matrix))
        rid = cur.fetchone()["id"]
        # B&M > PD only: the card leaves PO COMT > PP (and any other folder)
        cur.execute("delete from nav.item where report_id = %s and folder_id <> %s", (rid, f["id"]))
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rid))
        if not cur.fetchone():
            cur.execute("select coalesce(max(sort_order), 0) + 10 as s from nav.item where folder_id = %s", (f["id"],))
            cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s, 'report', %s, %s)",
                        (f["id"], rid, cur.fetchone()["s"]))
