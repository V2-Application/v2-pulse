"""VENDOR MEETING DETAILED REPORT (23-Dec-2026, Pinku: "create detailed report taking data
https://srm.v2retail.com/appointments?from=operations&tab=summary in vendor meeting" + the TIME HIERARCHY template) -
PO COMT > VENDOR MEETING. Page /mis/vmeet-report (mis_ui/pages/vmeet-report.js), shown inside its report page.

SUMMARY  DIV > SUB DIV x TD (the as-of day) and MTD (month start .. as-of day): TTL MEETING DONE, PLANNED MEETING (booked 1+
         day before the visit), ADHOC MEETING (booked the same day or walk-in), MEETING TAT > 1 HR (vendor in -> vendor out over
         60 minutes), MEETING DONE AND PPT NOT DONE (no PPT no. on the meeting report). Counts by the meeting date (vendor in,
         IST); a click on a count lists those meetings.
DETAIL   the portal's APPROVED SUMMARY: approved (confirmed) appointments by visit date with their meeting report - station,
         account manager, vendor, sub div, category, person met, PPT no., articles total / approved / rejected, samples left,
         vendor and buyer in / out, TAT, remarks. Date range (default month to date), filters, Excel.
DATA     PULSE.V_SRM_APPT_MEETINGS (snowflake/srm-appointments/03): SRM appointments + vendor_meeting_reports, copied by the SRM
         edge function at 07:30 / 10:30 / 13:30 / 16:30 IST (nothing changed in the SRM database). ~4k rows read once every 5
         minutes; everything else in memory.
"""
import datetime
import io
import threading
import time

from fastapi import APIRouter, Body, Depends, Response

from ..iam.context import Ctx
from ..web import require
from .mis_explorer_engine import make_reader
from .mis_vmeet import file_card, vm_folder

SRC = "V2RETAIL.PULSE.V_SRM_APPT_MEETINGS"
API = "/api/v1/mis/vmeet-report"
router = APIRouter(prefix=API)
_read, _connect = make_reader("mis-vmeet-report")
_LOCK = threading.Lock()
_CACHE = {"at": 0.0, "val": None}
TTL = 300

ROWS_SQL = f"""SELECT APPOINTMENT_NO, STATUS, VISIT_DATE, SLOT, SLOT_SORT, APPOINTMENT_DATE, VENDOR_CODE, VENDOR_NAME, VENDOR_CITY, WALK_IN,
       DIVISION AS DIV, SUB_DIVISION AS SUB_DIV, CATEGORY, SEASON, PRESENTATION_TYPE, PURPOSE_OF_VISIT, PERSON_TO_MEET_SRM, PERSON_MET,
       CONFIRMED_BY, STATION_NO, ACCOUNT_MANAGER, MEETING_TYPE, PPT_NO, TOTAL_ARTICLES, ARTICLES_APPROVED, ARTICLES_REJECTED,
       SAMPLES_LEFT_IN_HO, VENDOR_IN, VENDOR_OUT, BUYER_IN, BUYER_OUT, VENDOR_TAT_MINUTES, WAIT_MINUTES, MEETING_MINUTES,
       APPROVAL_REJECTION_DONE_BY, PPT_NOTING_DONE_BY, BUYER_REMARKS, COSTING_REMARKS, FINAL_REMARKS, MEETING_DATE, MEETING_DONE,
       BOOKED_DAYS, BOOKING, PPT_DONE,
       TO_VARCHAR(CONVERT_TIMEZONE('America/Los_Angeles', 'Asia/Kolkata', LOADED_AT), 'YYYY-MM-DD HH24:MI') AS LOADED
FROM {SRC}"""
TD_SQL = "SELECT CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS TD"
FILTERS = [("div", "DIV"), ("sub", "SUB_DIV"), ("am", "ACCOUNT_MANAGER"), ("status", "STATUS")]
DEFAULT_STATUS = "CONFIRMED"   # the portal's APPROVED SUMMARY lists confirmed appointments
# summary measures over meetings done: key, label, test
MEASURES = [("done", "TTL MEETING DONE"), ("planned", "PLANNED MEETING (>1 DAYS)"), ("adhoc", "ADHOC MEETING"),
            ("tat", "MEETING TAT > 1 HR"), ("noppt", "MEETING DONE AND PPT NOT DONE")]


def _hit(r, k):
    if not r["MEETING_DONE"]:
        return False
    if k == "done":
        return True
    if k == "planned":
        return r["BOOKING"] == "PLANNED"
    if k == "adhoc":
        return r["BOOKING"] == "ADHOC"
    if k == "tat":
        return (r["VENDOR_TAT_MINUTES"] or 0) > 60
    if k == "noppt":
        return not r["PPT_DONE"]
    return False


def _load():
    with _LOCK:
        if _CACHE["val"] is not None and time.time() - _CACHE["at"] < TTL:
            return _CACHE["val"]
        names, raw = _read(ROWS_SQL)
        rows = [dict(zip(names, r)) for r in raw]
        _n, t = _read(TD_SQL)
        td = (t[0][0] if t else None) or datetime.date.today()
        for r in rows:
            for k in ("DIV", "SUB_DIV", "STATUS"):
                r[k] = r.get(k) or "NOT GIVEN"
            r["ACCOUNT_MANAGER"] = (r.get("ACCOUNT_MANAGER") or "NOT GIVEN").strip().upper()
        val = {"rows": rows, "td": td, "loaded": max((r["LOADED"] for r in rows if r["LOADED"]), default="")}
        _CACHE.update(at=time.time(), val=val)
        return val


def _d(v, default):
    try:
        return datetime.date.fromisoformat(v) if v else default
    except ValueError:
        return default


def _iso(v):
    return v.isoformat() if hasattr(v, "isoformat") else v


def _hm(v):
    return v.strftime("%d-%m %H:%M") if v else None


def _row(r):
    return {"no": r["APPOINTMENT_NO"], "st": r["STATUS"], "vd": _iso(r["VISIT_DATE"]), "slot": r["SLOT"], "md": _iso(r["MEETING_DATE"]),
            "ad": _iso(r["APPOINTMENT_DATE"]), "stn": r["STATION_NO"], "am": r["ACCOUNT_MANAGER"], "vc": r["VENDOR_CODE"],
            "vn": r["VENDOR_NAME"], "city": r["VENDOR_CITY"], "div": r["DIV"], "sub": r["SUB_DIV"], "cat": r["CATEGORY"],
            "ptm": r["PERSON_TO_MEET_SRM"], "met": r["PERSON_MET"], "mtype": r["MEETING_TYPE"], "book": r["BOOKING"],
            "bdays": r["BOOKED_DAYS"], "walk": r["WALK_IN"], "ppt": r["PPT_NO"], "ta": r["TOTAL_ARTICLES"], "aa": r["ARTICLES_APPROVED"],
            "ar": r["ARTICLES_REJECTED"], "smp": r["SAMPLES_LEFT_IN_HO"], "vin": _hm(r["VENDOR_IN"]), "vout": _hm(r["VENDOR_OUT"]),
            "bin": _hm(r["BUYER_IN"]), "bout": _hm(r["BUYER_OUT"]), "tat": r["VENDOR_TAT_MINUTES"], "wait": r["WAIT_MINUTES"],
            "mmin": r["MEETING_MINUTES"], "done": r["MEETING_DONE"], "pptd": r["PPT_DONE"], "purpose": r["PURPOSE_OF_VISIT"],
            "rem": " / ".join(x.strip() for x in (r["FINAL_REMARKS"], r["BUYER_REMARKS"], r["COSTING_REMARKS"]) if x and x.strip()) or None,
            "k": [k for k, _l in MEASURES if _hit(r, k)]}


def build(asof="", dfrom="", dto="", div="", sub="", am="", status=""):
    data = _load()
    td = _d(asof, data["td"])
    mstart = td.replace(day=1)
    f, t = _d(dfrom, mstart), _d(dto, td)
    if f > t:
        f, t = t, f
    flt = {c: {x for x in v.split("|") if x} for (k, c), v in zip(FILTERS, (div, sub, am, status or DEFAULT_STATUS)) if v}
    if "ALL" in flt.get("STATUS", set()):
        flt.pop("STATUS")
    keep = [r for r in data["rows"] if all(r.get(c) in v for c, v in flt.items())]

    # summary: meetings done by meeting date, TD and MTD (status filter not applied - a meeting done is a meeting done)
    sflt = {c: v for c, v in flt.items() if c != "STATUS"}
    done = [r for r in data["rows"] if r["MEETING_DONE"] and r["MEETING_DATE"] and mstart <= r["MEETING_DATE"] <= td
            and all(r.get(c) in v for c, v in sflt.items())]   # only this month's meetings, so no all-zero DIV / SUB DIV rows
    periods = [("td", td, td), ("mtd", mstart, td)]

    def counts(xs, **kw):
        c = dict(kw)
        for p, a, b in periods:
            ps = [r for r in xs if r["MEETING_DATE"] and a <= r["MEETING_DATE"] <= b]
            c[p] = {k: sum(1 for r in ps if _hit(r, k)) for k, _l in MEASURES}
        return c

    grid = [counts(done, lvl="total", div="Total", sub="")]
    for dv in sorted({r["DIV"] for r in done}):
        drs = [r for r in done if r["DIV"] == dv]
        grid.append(counts(drs, lvl="div", div=dv, sub=""))
        for s in sorted({r["SUB_DIV"] for r in drs}):
            grid.append(counts([r for r in drs if r["SUB_DIV"] == s], lvl="sub", div=dv, sub=s))
    # rows the page needs: the detail range (by visit date) + every meeting done in the summary periods (for the clicks)
    det = [r for r in keep if r["VISIT_DATE"] and f <= r["VISIT_DATE"] <= t]
    det.sort(key=lambda r: (r["VISIT_DATE"], r["SLOT_SORT"] or 0, r["APPOINTMENT_NO"] or ""), reverse=True)
    summ = done
    opts = {k: sorted({r.get(c) for r in data["rows"] if r.get(c)}) for k, c in FILTERS}
    # value lists for the summary's Excel-style DIV / SUB DIV header filters: this month's meetings (account manager filter
    # only), SUB DIV within the chosen DIV - so a list never offers a value that would empty the table
    pool = [r for r in data["rows"] if r["MEETING_DONE"] and r["MEETING_DATE"] and mstart <= r["MEETING_DATE"] <= td
            and (not flt.get("ACCOUNT_MANAGER") or r.get("ACCOUNT_MANAGER") in flt["ACCOUNT_MANAGER"])]
    sum_opts = {"div": sorted({r["DIV"] for r in pool if r["DIV"]}),
                "sub": sorted({r["SUB_DIV"] for r in pool if r["SUB_DIV"] and (not flt.get("DIV") or r["DIV"] in flt["DIV"])})}
    return {"as_of": td.isoformat(), "mstart": mstart.isoformat(), "from": f.isoformat(), "to": t.isoformat(), "loaded": data["loaded"],
            "measures": [{"k": k, "t": l} for k, l in MEASURES], "grid": grid, "list": [_row(r) for r in det],
            "summ": [_row(r) for r in summ], "filters": {"div": div, "sub": sub, "am": am, "status": status or DEFAULT_STATUS},
            "options": opts, "sum_options": sum_opts}


@router.get("")
def report(asof: str = "", dfrom: str = "", dto: str = "", div: str = "", sub: str = "", am: str = "", status: str = "", refresh: int = 0,
           ctx: Ctx = Depends(require("mis.view"))):
    if refresh:
        _CACHE["at"] = 0.0
    return build(asof, dfrom, dto, div, sub, am, status)


COLS = [("APPT NO", "no", 20), ("VISIT DATE", "vd", 11), ("SLOT", "slot", 9), ("STATUS", "st", 11), ("STATION NO", "stn", 8),
        ("ACCOUNT MANAGER", "am", 18), ("VND CD", "vc", 10), ("VENDOR", "vn", 32), ("CITY", "city", 12), ("DIV", "div", 9),
        ("SUB DIV", "sub", 10), ("CATEGORY", "cat", 20), ("PERSON TO MEET (SRM)", "ptm", 20), ("PERSON MET", "met", 22),
        ("MEETING TYPE", "mtype", 20), ("BOOKING", "book", 9), ("BOOKED DAYS AHEAD", "bdays", 8), ("PPT NO", "ppt", 14),
        ("ARTICLES TOTAL", "ta", 8), ("ARTICLES APPROVED", "aa", 8), ("ARTICLES REJECTED", "ar", 8), ("SAMPLES LEFT IN HO", "smp", 8),
        ("VENDOR IN", "vin", 12), ("VENDOR OUT", "vout", 12), ("BUYER IN", "bin", 12), ("BUYER OUT", "bout", 12),
        ("VENDOR TAT (MIN)", "tat", 8), ("WAIT VENDOR IN -> BUYER IN (MIN)", "wait", 9), ("MEETING (MIN)", "mmin", 8),
        ("PURPOSE OF VISIT", "purpose", 30), ("REMARKS", "rem", 40)]


def _xlsx(rep, view=""):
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
    ws.title = "SUMMARY"
    ws.append([f"VENDOR MEETING SUMMARY - TD {rep['as_of']}, MTD {rep['mstart']} to {rep['as_of']} - SRM copied {rep['loaded']} IST"])
    ws.cell(1, 1).font = Font(name="Calibri", size=11, bold=True)
    for i, h in enumerate(["DIV", "SUB DIV"], 1):
        ws.cell(3, i, h)
        ws.merge_cells(start_row=3, start_column=i, end_row=4, end_column=i)
    c = 3
    for band in ("TD", "MTD"):
        ws.cell(3, c, band)
        ws.merge_cells(start_row=3, start_column=c, end_row=3, end_column=c + len(MEASURES) - 1)
        for j, (_k, lab) in enumerate(MEASURES):
            ws.cell(4, c + j, lab + " (CNT)")
        c += len(MEASURES)
    for ci in range(1, c):
        for rr in (3, 4):
            x = ws.cell(rr, ci)
            x.font, x.alignment, x.border = hf, ctr, bd
            x.fill = fill("FCE4D6" if ci > 2 else "DDEBF7")
    ws.row_dimensions[4].height = 45
    r = 5
    for g in rep["grid"]:
        vals = [g["div"] if g["lvl"] != "sub" else "", g["sub"]] + [g[p][k] for p in ("td", "mtd") for k, _l in MEASURES]
        for ci, v in enumerate(vals, 1):
            x = ws.cell(r, ci, (v or None) if ci > 2 else v)
            x.border, x.font = bd, hf if g["lvl"] != "sub" else hb
            x.alignment = Alignment(horizontal="left" if ci <= 2 else "center", vertical="center")
            if g["lvl"] == "total":
                x.fill = fill("FFF2CC")
            elif g["lvl"] == "div":
                x.fill = fill("EDF2F9")
        r += 1
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 12, 14
    for ci in range(3, c):
        ws.column_dimensions[get_column_letter(ci)].width = 13
    ws.freeze_panes = "C5"

    if view == "summary":
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()
    if view == "detail":
        wb.remove(ws)
    ws2 = wb.create_sheet("DETAILED")
    ws2.append([f"VENDOR MEETING DETAILED REPORT - visit date {rep['from']} to {rep['to']} - status {rep['filters']['status']} - SRM copied {rep['loaded']} IST"])
    ws2.cell(1, 1).font = Font(name="Calibri", size=11, bold=True)
    for ci, (h, _k, w) in enumerate(COLS, 1):
        x = ws2.cell(3, ci, h)
        x.font, x.alignment, x.border, x.fill = hf, ctr, bd, fill("DDEBF7")
        ws2.column_dimensions[get_column_letter(ci)].width = w
    ws2.row_dimensions[3].height = 36
    for ri, m in enumerate(rep["list"], 4):
        for ci, (_h, k, _w) in enumerate(COLS, 1):
            x = ws2.cell(ri, ci, m.get(k))
            x.font, x.border = hb, bd
    ws2.freeze_panes = "B4"
    ws2.auto_filter.ref = f"A3:{get_column_letter(len(COLS))}{max(3, 3 + len(rep['list']))}"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _xlsx_response(rep, view):
    name = (f"VENDOR_MEETING_SUMMARY_{rep['as_of']}.xlsx" if view == "summary"
            else f"VENDOR_MEETING_DETAILED_{rep['from']}_{rep['to']}.xlsx")
    return Response(_xlsx(rep, view), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/xlsx")
def report_xlsx(asof: str = "", dfrom: str = "", dto: str = "", div: str = "", sub: str = "", am: str = "", status: str = "",
                view: str = "", ctx: Ctx = Depends(require("mis.view"))):
    return _xlsx_response(build(asof, dfrom, dto, div, sub, am, status), view)


@router.post("/xlsx")
def report_xlsx_rows(body: dict = Body(...), ctx: Ctx = Depends(require("mis.view"))):
    """The DETAILED sheet for exactly the rows the page's Excel-style grid shows (its filters and sort): body = the page's
    parameters + nos = the appointment numbers in grid order."""
    g = lambda k: str(body.get(k) or "")   # noqa: E731
    rep = build(g("asof"), g("dfrom"), g("dto"), g("div"), g("sub"), g("am"), g("status"))
    nos = [str(x) for x in (body.get("nos") or [])][:20000]
    if nos:
        by = {m["no"]: m for m in rep["list"] + rep["summ"]}
        rep["list"] = [by[x] for x in nos if x in by]
    return _xlsx_response(rep, "detail")


REPORTS = [
    # 23-Dec-2026 (user): the summary is the folder's one liner, the list its detailed report - two cards, two pages, one module
    ("vendor-meeting-summary", "VENDOR MEETING SUMMARY - TIME HIERARCHY", "/mis/vmeet-oneliner", "report_one", 10,
     "Vendor meetings held at HO from the SRM portal: DIV > SUB DIV for TD and MTD - meetings done, planned (booked 1+ day "
     "ahead) / adhoc, meeting TAT over 1 hour, meeting done but PPT not done. Excel-style DIV / SUB DIV header filters; a click "
     "on a count lists those meetings. Excel. Data: SRM portal, copied to Snowflake at 07:30 / 10:30 / 13:30 / 16:30 IST.",
     ["SRM", "Vendor meeting"]),
    ("vendor-meeting-detailed", "VENDOR MEETING DETAILED REPORT", "/mis/vmeet-report", "report_detail", 20,
     "The SRM portal's Appointments > Approved summary as an Excel grid (tabs APPROVED / ALL STATUS): one row per appointment with "
     "its HO meeting report - station, account manager, vendor, DIV / SUB DIV, person met, PPT no., articles, samples, vendor / "
     "buyer in-out, TAT, remarks - with Tree / Detail, drill path, presets, filters and Excel download. Data: SRM portal, copied "
     "to Snowflake at 07:30 / 10:30 / 13:30 / 16:30 IST.",
     ["SRM", "Appointment", "Vendor meeting"]),
]


def seed(cur):
    import os
    if (os.environ.get("PULSE_SKIP_DEPLOY_FOLDERS") or "").strip() == "1":
        return
    if not vm_folder(cur, "MEETING"):
        return
    for code, name, url, matrix, sort, desc, tags in REPORTS:
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                    " values (%s, %s, %s, 'department', 'SOURCING', 'Data Platform', 'link', %s, %s, %s)"
                    " on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url,"
                    " matrix = excluded.matrix, audience_roles = '{}' returning id", (code, name, desc, url, tags, matrix))
        rid = cur.fetchone()["id"]
        file_card(cur, rid, "MEETING", sort)
