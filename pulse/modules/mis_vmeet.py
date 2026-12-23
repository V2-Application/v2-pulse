"""NEXT 7 DAYS VENDOR MEETING - DIVISION WISE (23-Dec-2026, Pinku: "create a report on v2pulse taking reference srm portal for next
7 days meeting division wise", https://srm.v2retail.com/appointments) - PO COMT > VENDOR MEETING. Page /mis/vmeet-summary
(mis_ui/pages/vmeet-summary.js), shown inside its report page.

GRID     DIV > SUB DIV rows x the next 7 visit dates (today .. today + 6, IST), each day CONFIRMED / PENDING meetings, and a total;
         a click on a count lists those meetings underneath (appointment no., visit date / slot, vendor, person to meet, purpose...).
FILTERS  DIV / PERSON TO MEET / TYPE (portal "presentation type") / STATUS (default CONFIRMED + PENDING; cancelled / rejected / sent
         back can be picked). Excel: the grid and the meeting list.
DATA     PULSE.V_SRM_APPOINTMENTS (snowflake/srm-appointments): the SRM portal's appointments, copied by the SRM edge function
         push-srm-reports-to-snowflake (lanes appt / appt_vendors / appt_people) at 07:30 / 10:30 / 13:30 / 16:30 IST; nothing is
         changed in the SRM database. A few dozen rows read once every 5 minutes; everything else in memory.
"""
import datetime
import io
import threading
import time

from fastapi import APIRouter, Depends, Response

from ..iam.context import Ctx
from ..web import require
from .mis_explorer_engine import make_reader

SRC = "V2RETAIL.PULSE.V_SRM_APPOINTMENTS"
API = "/api/v1/mis/vmeet-summary"
router = APIRouter(prefix=API)
_read, _connect = make_reader("mis-vmeet-summary")
_LOCK = threading.Lock()
_CACHE = {"at": 0.0, "val": None}
TTL = 300
DAYS = 7
DEFAULT_ST = ["CONFIRMED", "PENDING"]

ROWS_SQL = f"""WITH td AS (SELECT CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS D)
SELECT a.APPOINTMENT_NO, a.STATUS, a.VISIT_DATE, a.SLOT, a.SLOT_TIME, a.APPOINTMENT_DATE, a.VENDOR_CODE, a.VENDOR_NAME, a.VENDOR_CITY,
       a.WALK_IN, a.DIVISION AS DIV, a.SUB_DIVISION AS SUB_DIV, a.MAJOR_CATEGORY, a.SEASON, a.PRESENTATION_TYPE AS PTYPE,
       a.SAMPLE_TYPE, a.SAMPLE_COUNT, a.PURPOSE_OF_VISIT AS PURPOSE, a.PERSON_TO_MEET AS PTM, a.CONFIRMED_BY, a.CONFIRMED_DT,
       TO_VARCHAR(CONVERT_TIMEZONE('America/Los_Angeles', 'Asia/Kolkata', a.LOADED_AT), 'YYYY-MM-DD HH24:MI') AS LOADED, td.D AS TD
FROM {SRC} a CROSS JOIN td
WHERE a.VISIT_DATE BETWEEN td.D AND DATEADD('day', {DAYS - 1}, td.D)"""
# LOADED_AT is the push's current_timestamp()::timestamp_ntz = Snowflake session time (America/Los_Angeles)
LOAD_SQL = (f"SELECT TO_VARCHAR(CONVERT_TIMEZONE('America/Los_Angeles', 'Asia/Kolkata', MAX(LOADED_AT)), 'YYYY-MM-DD HH24:MI') AS L,"
            f" CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS TD FROM {SRC}")
# 23-Dec-2026 (user: "use filter"): Excel-style checklist filters on the page; every value list may be a|b|c; + SUB DIV
FILTERS = [("div", "DIV"), ("sub", "SUB_DIV"), ("ptm", "PTM"), ("ptype", "PTYPE"), ("status", "STATUS")]


def _slot_key(r):
    t = r.get("SLOT_TIME") or ""
    return (r["VISIT_DATE"], t, r.get("APPOINTMENT_NO") or "")


def _load():
    with _LOCK:
        if _CACHE["val"] is not None and time.time() - _CACHE["at"] < TTL:
            return _CACHE["val"]
        names, raw = _read(ROWS_SQL)
        rows = [dict(zip(names, r)) for r in raw]
        _n, lr = _read(LOAD_SQL)
        loaded, td = (lr[0][0], lr[0][1]) if lr else ("", None)
        td = td or datetime.date.today()
        for r in rows:
            for k in ("DIV", "SUB_DIV", "PTM", "PTYPE", "STATUS"):
                r[k] = r.get(k) or "NOT GIVEN"
        rows.sort(key=_slot_key)
        val = {"rows": rows, "td": td, "loaded": loaded or ""}
        _CACHE.update(at=time.time(), val=val)
        return val


def _flt(args):
    out = {c: {x for x in (args.get(k) or "").split("|") if x} for k, c in FILTERS if args.get(k)}
    out.setdefault("STATUS", set(DEFAULT_ST))
    if "ALL" in out["STATUS"]:   # the page's STATUS "All"
        out.pop("STATUS")
    return out


def _iso(v):
    return v.isoformat() if hasattr(v, "isoformat") else v


def build(div="", ptm="", ptype="", status="", sub=""):
    data = _load()
    td = data["td"]
    days = [td + datetime.timedelta(days=i) for i in range(DAYS)]
    flt = _flt({"div": div, "sub": sub, "ptm": ptm, "ptype": ptype, "status": status})
    rows = [r for r in data["rows"] if all(r.get(c) in v for c, v in flt.items())]

    def counts(xs, **kw):
        c = dict(kw, d=[], t={"c": 0, "p": 0, "o": 0, "n": len(xs)})
        for d in days:
            ds = [r for r in xs if r["VISIT_DATE"] == d]
            x = {"c": sum(1 for r in ds if r["STATUS"] == "CONFIRMED"), "p": sum(1 for r in ds if r["STATUS"] == "PENDING")}
            x["o"] = len(ds) - x["c"] - x["p"]
            x["n"] = len(ds)
            c["d"].append(x)
            for k in ("c", "p", "o"):
                c["t"][k] += x[k]
        return c

    grid = [counts(rows, lvl="total", div="Total", sub="")]
    for dv in sorted({r["DIV"] for r in rows}):
        drs = [r for r in rows if r["DIV"] == dv]
        grid.append(counts(drs, lvl="div", div=dv, sub=""))
        for s in sorted({r["SUB_DIV"] for r in drs}):
            grid.append(counts([r for r in drs if r["SUB_DIV"] == s], lvl="sub", div=dv, sub=s))
    lst = [{"no": r["APPOINTMENT_NO"], "st": r["STATUS"], "vd": _iso(r["VISIT_DATE"]), "slot": r["SLOT"], "ad": _iso(r["APPOINTMENT_DATE"]),
            "vc": r["VENDOR_CODE"], "vn": r["VENDOR_NAME"], "city": r["VENDOR_CITY"], "walk": r["WALK_IN"], "div": r["DIV"],
            "sub": r["SUB_DIV"], "mc": r["MAJOR_CATEGORY"], "ssn": r["SEASON"], "type": r["PTYPE"], "stype": r["SAMPLE_TYPE"],
            "scnt": r["SAMPLE_COUNT"], "purpose": r["PURPOSE"], "ptm": r["PTM"], "cby": r["CONFIRMED_BY"], "cdt": _iso(r["CONFIRMED_DT"])}
           for r in rows]
    opts = {k: sorted({r.get(c) for r in data["rows"] if r.get(c)}) for k, c in FILTERS}
    return {"as_of": td.isoformat(), "loaded": data["loaded"], "days": [d.isoformat() for d in days], "grid": grid, "list": lst,
            "subs": sorted({(r["DIV"], r["SUB_DIV"]) for r in data["rows"]}),
            "filters": {"div": div, "sub": sub, "ptm": ptm, "ptype": ptype, "status": status or "|".join(DEFAULT_ST)}, "options": opts}


@router.get("")
def summary(div: str = "", ptm: str = "", ptype: str = "", status: str = "", sub: str = "", refresh: int = 0, ctx: Ctx = Depends(require("mis.view"))):
    if refresh:
        _CACHE["at"] = 0.0
    return build(div, ptm, ptype, status, sub)


def _dm(iso):
    d = datetime.date.fromisoformat(iso)
    return d.strftime("%a %d-%b").upper()


def _xlsx(rep):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    thin = Side(style="thin", color="000000")
    bd = Border(left=thin, right=thin, top=thin, bottom=thin)
    fill = lambda c: PatternFill("solid", fgColor=c)   # noqa: E731
    hf, hb = Font(name="Calibri", size=9, bold=True), Font(name="Calibri", size=9)
    ctr = Alignment(horizontal="center", vertical="center", wrap_text=True)
    flt = ", ".join(f"{k.upper()} = {v}" for k, v in rep["filters"].items() if v) or "none"
    title = f"NEXT 7 DAYS VENDOR MEETING - DIVISION WISE - {rep['days'][0]} to {rep['days'][-1]} - SRM copied {rep['loaded']} IST - filters: {flt}"
    wb = Workbook()
    ws = wb.active
    ws.title = "DIVISION WISE"
    ws.append([title])
    ws.cell(1, 1).font = Font(name="Calibri", size=11, bold=True)
    for i, h in enumerate(["DIV", "SUB DIV"], 1):
        ws.cell(3, i, h)
        ws.merge_cells(start_row=3, start_column=i, end_row=4, end_column=i)
    c = 3
    for band in [_dm(d) for d in rep["days"]] + ["TOTAL"]:
        ws.cell(3, c, band)
        ws.merge_cells(start_row=3, start_column=c, end_row=3, end_column=c + 2)
        for j, h in enumerate(["CONF", "PEND", "TOTAL"]):
            ws.cell(4, c + j, h)
        c += 3
    for ci in range(1, c):
        for rr in (3, 4):
            x = ws.cell(rr, ci)
            x.font, x.alignment, x.border = hf, ctr, bd
            x.fill = fill("FCE4D6" if ci > 2 else "DDEBF7")
    r = 5
    for g in rep["grid"]:
        vals = [g["div"] if g["lvl"] != "sub" else "", g["sub"]]
        for x in g["d"] + [g["t"]]:
            vals += [x["c"], x["p"], x["c"] + x["p"] + x["o"]]
        for ci, v in enumerate(vals, 1):
            x = ws.cell(r, ci, (v or None) if ci > 2 else v)
            x.border, x.font = bd, hf if g["lvl"] != "sub" else hb
            x.alignment = Alignment(horizontal="left" if ci <= 2 else "center", vertical="center")
            if g["lvl"] == "total":
                x.fill = fill("FFF2CC")
            elif g["lvl"] == "div":
                x.fill = fill("EDF2F9")
        r += 1
    ws.column_dimensions["A"].width = 14
    ws.column_dimensions["B"].width = 16
    for ci in range(3, c):
        ws.column_dimensions[get_column_letter(ci)].width = 7
    ws.freeze_panes = "C5"

    ws2 = wb.create_sheet("MEETING LIST")
    ws2.append([title])
    ws2.cell(1, 1).font = Font(name="Calibri", size=11, bold=True)
    heads = [("VISIT DATE", "vd", 11), ("SLOT", "slot", 9), ("STATUS", "st", 11), ("APPOINTMENT NO", "no", 20), ("DIV", "div", 10),
             ("SUB DIV", "sub", 12), ("VND CD", "vc", 11), ("VENDOR", "vn", 34), ("CITY", "city", 12), ("PERSON TO MEET", "ptm", 22),
             ("TYPE", "type", 16), ("SEASON", "ssn", 11), ("MAJ CAT", "mc", 30), ("PURPOSE OF VISIT", "purpose", 44),
             ("SAMPLE TYPE", "stype", 12), ("SAMPLES", "scnt", 9), ("APPOINTMENT DATE", "ad", 12), ("CONFIRMED BY", "cby", 20),
             ("CONFIRMED DT", "cdt", 12)]
    for ci, (h, _k, w) in enumerate(heads, 1):
        x = ws2.cell(3, ci, h)
        x.font, x.alignment, x.border, x.fill = hf, ctr, bd, fill("DDEBF7")
        ws2.column_dimensions[get_column_letter(ci)].width = w
    for ri, m in enumerate(rep["list"], 4):
        for ci, (_h, k, _w) in enumerate(heads, 1):
            x = ws2.cell(ri, ci, m.get(k))
            x.font, x.border = hb, bd
    ws2.freeze_panes = "A4"
    ws2.auto_filter.ref = f"A3:{get_column_letter(len(heads))}{max(3, 3 + len(rep['list']))}"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@router.get("/xlsx")
def summary_xlsx(div: str = "", ptm: str = "", ptype: str = "", status: str = "", sub: str = "", ctx: Ctx = Depends(require("mis.view"))):
    rep = build(div, ptm, ptype, status, sub)
    name = f"VENDOR_MEETING_NEXT_7_DAYS_{rep['as_of']}.xlsx"
    return Response(_xlsx(rep), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


# ---- library: PO COMT > VENDOR MEETING (the folder exists, empty, 23-Dec-2026)
REPORTS = [
    ("vendor-meeting-7days", "NEXT 7 DAYS VENDOR MEETING - DIVISION WISE", "/mis/vmeet-summary", "report_one", 10,
     "Vendor meetings booked in the SRM portal (Appointments) for the next 7 days, DIV > SUB DIV by visit date: confirmed and "
     "pending meetings per day and in total; a click on a count lists the meetings (vendor, slot, person to meet, purpose). "
     "Excel. Data: SRM portal appointments, copied to Snowflake at 07:30 / 10:30 / 13:30 / 16:30 IST.",
     ["SRM", "Appointment", "Vendor meeting"]),
    # 23-Dec-2026 (user: "same like create this in one liner and this is detailed"): the page above is the one liner, the meeting
    # list is its own explorer report (pulse/modules/mis_vmeet_explorers.py, SPECS[PAGE7])
    ("vendor-meeting-7days-detailed", "NEXT 7 DAYS VENDOR MEETING - DETAILED", "/mis/vmeet-7d-report", "report_detail", 20,
     "Every vendor meeting booked in the SRM portal (Appointments) for today and the next 6 days, one row per appointment: visit "
     "date, slot, status, DIV / SUB DIV / MAJ CAT, vendor, city, person to meet, type, season, samples, purpose of visit, booked "
     "on, planned / adhoc, confirmed by. Tabs CONFIRMED + PENDING / CONFIRMED / PENDING / ALL STATUS; tree or Excel-style grid "
     "with filters, presets and Excel. Data: SRM portal appointments, copied to Snowflake at 07:30 / 10:30 / 13:30 / 16:30 IST.",
     ["SRM", "Appointment", "Vendor meeting"]),
]


def seed(cur):
    import os
    # a local run on the live database (PULSE_SKIP_DEPLOY_FOLDERS=1, see pulse/seed.py) must not file the card before the server
    # has the page - it appears when the deployed server starts
    if (os.environ.get("PULSE_SKIP_DEPLOY_FOLDERS") or "").strip() == "1":
        return
    if not vm_folder(cur, "APPOINTMENT"):
        return
    for code, name, url, matrix, sort, desc, tags in REPORTS:
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                    " values (%s, %s, %s, 'department', 'SOURCING', 'Data Platform', 'link', %s, %s, %s)"
                    " on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url,"
                    # the card is filed before deploy for REPORT_BUILDER only (local test on the shared library); the deployed
                    # server opens it to everyone
                    " matrix = excluded.matrix, audience_roles = '{}' returning id", (code, name, desc, url, tags, matrix))
        rid = cur.fetchone()["id"]
        file_card(cur, rid, "APPOINTMENT", sort)


# 23-Dec-2026: PO COMT > VENDOR MEETING has two sub-folders (user): APPOINTMENT (what is booked: NEXT 7 DAYS) and MEETING
# (what happened: the DETAILED REPORT). Each card lives only in its sub-folder; a copy left in the parent is taken out.
SUBFOLDERS = {"APPOINTMENT": ("Vendor appointments booked in the SRM portal", 10), "MEETING": ("Vendor meetings held at HO (SRM meeting reports)", 20)}


def vm_folder(cur, sub):
    """The VENDOR MEETING sub-folder `sub` (made once). Returns (parent id, sub-folder id), or None when VENDOR MEETING is missing."""
    import uuid
    cur.execute("select id, path from nav.folder where tree = 'custom:pocomt' and section = 'reports' and parent_id is null"
                " and lower(name) = 'vendor meeting' and not is_archived order by created_at limit 1")
    p = cur.fetchone()
    if not p:
        return None
    cur.execute("select id from nav.folder where section = 'reports' and parent_id = %s and lower(name) = lower(%s) and not is_archived"
                " order by created_at limit 1", (p["id"], sub))
    f = cur.fetchone()
    if f:
        return p["id"], f["id"]
    desc, sort = SUBFOLDERS[sub]
    fid = uuid.uuid4()
    cur.execute("insert into nav.folder (id, tree, parent_id, name, description, path, sort_order) values (%s,%s,%s,%s,%s,%s,%s)",
                (fid, "custom:pocomt", p["id"], sub, desc, "%s%s/" % (p["path"], fid), sort))
    return p["id"], fid


def file_card(cur, rid, sub, sort):
    """File report `rid` in VENDOR MEETING > `sub` once, and take it out of the VENDOR MEETING folder itself."""
    ids = vm_folder(cur, sub)
    if not ids:
        return
    parent, fid = ids
    cur.execute("delete from nav.item where folder_id = %s and report_id = %s", (parent, rid))
    cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (fid, rid))
    if not cur.fetchone():
        cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s, 'report', %s, %s)", (fid, rid, sort))
