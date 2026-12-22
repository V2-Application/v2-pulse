"""VENDOR GRT SUMMARY REPORT + VENDOR GRT DASHBOARD (22-Dec-2026, user: "create dashboard, summary report, detailed report inside
vender grt under po comt") - PO COMT > VENDOR GRT, next to the VENDOR GRT DETAILED REPORT (mis_vgrt_explorers). Pages
/mis/vgrt-summary (mis_ui/pages/vgrt-summary.js) and /mis/vgrt-dashboard (pages/vgrt-dashboard.js), shown inside their report pages.

SUMMARY  three tables, Excel with one sheet each:
         DIV WISE SUMMARY            DIV > SUB DIV: dispatch pending and dispatch done GRT lines / box / qty / value, total
         PENDING AGEING WISE SUMMARY DIV > SUB DIV: pending lines by days since handover to CLA (0-7 / 8-15 / 16-30 / > 30), value
         VENDOR WISE PENDING SUMMARY vendor: city, lines, GRT box / qty / value, oldest handover, days pending, ageing buckets
DASHBOARD KPI cards (total / dispatch pending / dispatch done / pending value / vendors pending), status by DIV, pending ageing,
         dispatch TAT, 12-month handover vs dispatch trend, GRT reason groups, pending value by city, top vendors pending;
         filters DC / DIV / CITY / REASON GROUP (DC = KOLKATA / SHED-C).
DATA     PULSE.V_DC_VENDOR_GRT (the Kolkata DC and Shed-C DC vendor GRT Excel, copied at 10:00 and 18:30 IST), a few hundred rows read once
         every 5 minutes; everything else in memory.
"""
import collections
import datetime
import io
import threading
import time

from fastapi import APIRouter, Depends, Response

from ..iam.context import Ctx
from ..web import require
from .mis_vgrt_explorers import SRC, _read, reason_group

router = APIRouter(prefix="/api/v1/mis/vgrt-dashboard")
sum_router = APIRouter(prefix="/api/v1/mis/vgrt-summary")
_LOCK = threading.Lock()
_CACHE = {"at": 0.0, "val": None}
TTL = 300

AGE_B = [("0-3 DAYS", 0, 3), ("4-7 DAYS", 4, 7), ("8-15 DAYS", 8, 15), ("16-30 DAYS", 16, 30), ("> 30 DAYS", 31, 10 ** 6)]
SUM_B = [("a07", "0-7 DAYS", 0, 7), ("a15", "8-15 DAYS", 8, 15), ("a30", "16-30 DAYS", 16, 30), ("agt30", "> 30 DAYS", 31, 10 ** 6)]

ROWS_SQL = f"""SELECT IFF(g.STATUS = 'PENDING', 'P', 'D') AS ST, g.GRT_NO, g.DC, COALESCE(g.DIV, 'NOT GIVEN') AS DIV,
       COALESCE(g.SUB_DIV, 'NOT GIVEN') AS SUB_DIV, COALESCE(g.CITY, 'NOT GIVEN') AS CITY,
       COALESCE(g.VENDOR_CODE, g.VENDOR_NAME, 'NOT GIVEN') AS VC, COALESCE(g.VENDOR_NAME, g.VENDOR_CODE, 'NOT GIVEN') AS VN,
       g.GRT_BOX AS GBOX, g.GRT_QTY AS GQTY, g.GRT_VALUE AS GVAL, g.GRT_REASON AS REASON,
       g.GE_DATE AS GE, g.HANDOVER_DT AS HO, g.DISPATCH_DT AS DISP,
       TO_CHAR(g.FILE_MODIFIED, 'YYYY-MM-DD HH24:MI') AS SAVED, TO_CHAR(g.LOADED_AT, 'YYYY-MM-DD HH24:MI') AS LOADED,
       CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS TD
FROM {SRC} g"""
FILTERS = [("dc", "DC"), ("div", "DIV"), ("city", "CITY"), ("reason", "RGRP")]


def _num(v):
    return float(v) if v is not None else 0.0


def _load():
    with _LOCK:
        if _CACHE["val"] is not None and time.time() - _CACHE["at"] < TTL:
            return _CACHE["val"]
        names, raw = _read(ROWS_SQL)
        rows = [dict(zip(names, r)) for r in raw]
        td = max((r["TD"] for r in rows if r["TD"]), default=None) or datetime.date.today()
        for r in rows:
            r["RGRP"] = reason_group(r["REASON"])
            for k in ("GBOX", "GQTY", "GVAL"):
                r[k] = _num(r[k])
            # pending: days since handover to CLA (today); done: dispatch TAT (handover -> dispatch)
            if r["ST"] == "P":
                r["AGE"] = max(0, (td - r["HO"]).days) if r["HO"] else None
            else:
                r["AGE"] = max(0, (r["DISP"] - r["HO"]).days) if r["HO"] and r["DISP"] else None
        val = {"rows": rows, "td": td, "loaded": max((r["LOADED"] for r in rows if r["LOADED"]), default=""),
               "saved": max((r["SAVED"] for r in rows if r["SAVED"]), default="")}
        _CACHE.update(at=time.time(), val=val)
        return val


def _flt(args):
    return {c: {x for x in (args.get(k) or "").split("|") if x} for k, c in FILTERS if args.get(k)}


def _keep(rows, flt):
    return [r for r in rows if all(r.get(c) in v for c, v in flt.items())]


def _in(v, lo, hi):
    return v is not None and lo <= v <= hi


def _avg(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 1) if xs else None


def _opts(rows):
    return {k: sorted({r.get(c) for r in rows if r.get(c)}) for k, c in FILTERS}


# ---------------------------------------------------------------------------------------------------- summary (three tables)
def _tot(xs):
    return {"n": len(xs), "box": sum(r["GBOX"] for r in xs), "qty": sum(r["GQTY"] for r in xs), "val": round(sum(r["GVAL"] for r in xs), 2)}


def build_summary(div="", city="", reason="", dc=""):
    data = _load()
    flt = _flt({"dc": dc, "div": div, "city": city, "reason": reason})
    rows = _keep(data["rows"], flt)
    P = [r for r in rows if r["ST"] == "P"]

    def drow(xs, **kw):
        p, d = [r for r in xs if r["ST"] == "P"], [r for r in xs if r["ST"] == "D"]
        return dict(kw, p=_tot(p), d=_tot(d), t=_tot(xs))

    def arow(xs, **kw):
        c = dict(kw, n=len(xs), val=round(sum(r["GVAL"] for r in xs), 2), max=max((r["AGE"] for r in xs if r["AGE"] is not None), default=None))
        for k, _l, lo, hi in SUM_B:
            c[k] = sum(1 for r in xs if _in(r["AGE"], lo, hi))
        return c

    divs = sorted({r["DIV"] for r in rows})
    div_rows = [drow(rows, lvl="total", div="Total", sub="")]
    for d in divs:
        for j, s in enumerate(sorted({r["SUB_DIV"] for r in rows if r["DIV"] == d})):
            div_rows.append(drow([r for r in rows if r["DIV"] == d and r["SUB_DIV"] == s], lvl="sub", div=d, sub=s, first=j == 0))
    age_rows = [arow(P, lvl="total", div="Total", sub="")]
    for d in sorted({r["DIV"] for r in P}):
        for j, s in enumerate(sorted({r["SUB_DIV"] for r in P if r["DIV"] == d})):
            age_rows.append(arow([r for r in P if r["DIV"] == d and r["SUB_DIV"] == s], lvl="sub", div=d, sub=s, first=j == 0))
    vend = collections.OrderedDict()
    for r in P:
        vend.setdefault(r["VC"], []).append(r)
    ven_rows = []
    for vc, xs in vend.items():
        a = arow(xs, lvl="vendor", vc=vc, vn=xs[0]["VN"], city=xs[0]["CITY"])
        a.update(box=sum(r["GBOX"] for r in xs), qty=sum(r["GQTY"] for r in xs),
                 oldest=min((r["HO"] for r in xs if r["HO"]), default=None))
        a["oldest"] = a["oldest"].isoformat() if a["oldest"] else None
        ven_rows.append(a)
    ven_rows.sort(key=lambda x: (-(x["max"] or 0), -x["val"]))
    ven_tot = arow(P, lvl="total", vc="", vn="Total", city="")
    ven_tot.update(box=sum(r["GBOX"] for r in P), qty=sum(r["GQTY"] for r in P), oldest=None)
    return {"as_of": data["td"].isoformat(), "loaded": data["loaded"], "saved": data["saved"],
            "pending": len(P), "done": len(rows) - len(P), "div": div_rows, "age": age_rows, "vendor": [ven_tot] + ven_rows,
            "age_b": [{"k": k, "t": t} for k, t, _a, _b in SUM_B],
            "filters": {"dc": dc, "div": div, "city": city, "reason": reason}, "options": _opts(data["rows"])}


@sum_router.get("")
def summary(div: str = "", city: str = "", reason: str = "", dc: str = "", refresh: int = 0, ctx: Ctx = Depends(require("mis.view"))):
    if refresh:
        _CACHE["at"] = 0.0
    return build_summary(div, city, reason, dc)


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
    bk = [b["t"] for b in rep["age_b"]]
    q = ["LINES", "GRT BOX", "GRT QTY", "GRT VALUE"]
    # sheet: (title, [(band or None, [headings])], rows -> [values], text columns)
    sheets = [
        ("DIV WISE SUMMARY", [(None, ["DIV", "SUB DIV"]), ("DISPATCH PENDING", q), ("DISPATCH DONE", q), ("TOTAL", ["LINES", "GRT VALUE"])],
         rep["div"], lambda r: [r["div"] if r["lvl"] == "total" or r.get("first") else "", r["sub"],
                                r["p"]["n"], r["p"]["box"], r["p"]["qty"], r["p"]["val"], r["d"]["n"], r["d"]["box"], r["d"]["qty"],
                                r["d"]["val"], r["t"]["n"], r["t"]["val"]], 2),
        ("PENDING AGEING WISE SUMMARY", [(None, ["DIV", "SUB DIV", "PENDING LINES"]), ("DAYS SINCE HANDOVER TO CLA", bk),
                                         (None, ["PENDING GRT VALUE", "MAX DAYS PENDING"])],
         rep["age"], lambda r: [r["div"] if r["lvl"] == "total" or r.get("first") else "", r["sub"], r["n"]]
         + [r[b["k"]] for b in rep["age_b"]] + [r["val"], r["max"]], 2),
        ("VENDOR WISE PENDING SUMMARY", [(None, ["VND CD", "VND NAME", "CITY", "OLDEST HANDOVER"]), ("PENDING GRT", q),
                                         ("DAYS SINCE HANDOVER TO CLA", bk), (None, ["MAX DAYS PENDING"])],
         rep["vendor"], lambda r: [r["vc"], r["vn"], r["city"], r["oldest"], r["n"], r["box"], r["qty"], r["val"]]
         + [r[b["k"]] for b in rep["age_b"]] + [r["max"]], 4),
    ]
    wb = Workbook()
    for idx, (title, bands, rows, vals, ntext) in enumerate(sheets):
        ws = wb.active if idx == 0 else wb.create_sheet()
        ws.title = title[:31]
        ws.append([f"VENDOR GRT SUMMARY REPORT - {title} - DC {rep['filters']['dc'] or 'ALL'} - newest file saved {rep['saved']} IST, copied {rep['loaded']} IST - filters: {flt}"])
        ws.cell(1, 1).font = Font(name="Calibri", size=11, bold=True)
        r0, c = 3, 1
        for band, heads in bands:
            if band:
                ws.cell(r0, c, band)
                ws.merge_cells(start_row=r0, start_column=c, end_row=r0, end_column=c + len(heads) - 1)
                for i, h in enumerate(heads):
                    ws.cell(r0 + 1, c + i, h)
            else:
                for i, h in enumerate(heads):
                    ws.cell(r0, c + i, h)
                    ws.merge_cells(start_row=r0, start_column=c + i, end_row=r0 + 1, end_column=c + i)
            for i in range(len(heads)):
                for rr in (r0, r0 + 1):
                    x = ws.cell(rr, c + i)
                    x.font, x.alignment, x.border = hf, ctr, bd
                    x.fill = fill("FCE4D6" if band else "DDEBF7")
            c += len(heads)
        r = r0 + 2
        for row in rows:
            for ci, v in enumerate(vals(row), 1):
                x = ws.cell(r, ci, (v or None) if ci > ntext else v)
                x.border, x.font = bd, hf if row["lvl"] == "total" else hb
                x.alignment = Alignment(horizontal="left" if ci <= ntext else "center", vertical="center")
                if ci > ntext and isinstance(v, float):
                    x.number_format = "#,##0"
                if row["lvl"] == "total":
                    x.fill = fill("FFF2CC")
            r += 1
        for ci in range(1, c):
            ws.column_dimensions[get_column_letter(ci)].width = 34 if (title.startswith("VENDOR") and ci == 2) else 14
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@sum_router.get("/xlsx")
def summary_xlsx(div: str = "", city: str = "", reason: str = "", dc: str = "", ctx: Ctx = Depends(require("mis.view"))):
    rep = build_summary(div, city, reason, dc)
    name = f"VENDOR_GRT_SUMMARY_{rep['as_of']}.xlsx"
    return Response(_xlsx(rep), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


# ---------------------------------------------------------------------------------------------------- dashboard
def build_dashboard(flt):
    data = _load()
    td = data["td"]
    mtd = td.replace(day=1)
    rows = _keep(data["rows"], flt)
    P, D = [r for r in rows if r["ST"] == "P"], [r for r in rows if r["ST"] == "D"]
    dm = [r for r in D if r["DISP"] and r["DISP"] >= mtd]
    kpi = {"total": dict(_tot(rows), vendors=len({r["VC"] for r in rows})),
           "pending": dict(_tot(P), avg=_avg(r["AGE"] for r in P), gt15=sum(1 for r in P if (r["AGE"] or 0) > 15),
                           max=max((r["AGE"] for r in P if r["AGE"] is not None), default=None)),
           "done": dict(_tot(D), mtd=len(dm), tat=_avg(r["AGE"] for r in D)),
           "vendors": {"n": len({r["VC"] for r in P}), "cities": len({r["CITY"] for r in P})}}
    g = collections.OrderedDict()
    for r in rows:
        x = g.setdefault(r["DIV"], {"k": r["DIV"], "P": 0, "D": 0, "pv": 0.0})
        x[r["ST"]] += 1
        if r["ST"] == "P":
            x["pv"] += r["GVAL"]
    by_div = sorted(g.values(), key=lambda x: -(x["P"] + x["D"]))
    pend_age = [{"k": lab, "n": sum(1 for r in P if _in(r["AGE"], lo, hi)), "v": round(sum(r["GVAL"] for r in P if _in(r["AGE"], lo, hi)))}
                for lab, lo, hi in AGE_B]
    tat = [{"k": lab, "n": sum(1 for r in D if _in(r["AGE"], lo, hi))} for lab, lo, hi in AGE_B]
    rg = collections.OrderedDict()
    for r in rows:
        x = rg.setdefault(r["RGRP"], {"k": r["RGRP"], "P": 0, "D": 0, "v": 0.0})
        x[r["ST"]] += 1
        x["v"] += r["GVAL"]
    reasons = sorted(rg.values(), key=lambda x: -(x["P"] + x["D"]))
    cities = collections.defaultdict(float)
    for r in P:
        cities[r["CITY"]] += r["GVAL"]
    by_city = sorted(({"k": k, "n": round(v)} for k, v in cities.items()), key=lambda x: -x["n"])[:12]
    vend = {}
    for r in P:
        v = vend.setdefault(r["VC"], {"k": r["VC"], "name": r["VN"], "city": r["CITY"], "n": 0, "qty": 0.0, "val": 0.0, "max": None})
        v["n"] += 1
        v["qty"] += r["GQTY"]
        v["val"] += r["GVAL"]
        if r["AGE"] is not None:
            v["max"] = max(v["max"] or 0, r["AGE"])
    vendors = sorted(vend.values(), key=lambda x: (-(x["max"] or 0), -x["val"]))[:10]
    months = []
    y, m = td.year, td.month
    for _i in range(12):
        months.insert(0, (y, m))
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)

    def monthly(rs, col):
        c = collections.Counter((r[col].year, r[col].month) for r in rs if r[col])
        return [c.get(k, 0) for k in months]

    trend = {"labels": ["%04d-%02d" % k for k in months], "handover": monthly(rows, "HO"), "dispatched": monthly(D, "DISP")}
    return {"as_of": td.isoformat(), "loaded": data["loaded"], "saved": data["saved"], "kpi": kpi, "by_div": by_div,
            "pend_age": pend_age, "tat": tat, "reasons": reasons, "by_city": by_city, "vendors": vendors, "trend": trend,
            "options": _opts(data["rows"])}


@router.get("")
def dashboard(div: str = "", city: str = "", reason: str = "", dc: str = "", refresh: int = 0, ctx: Ctx = Depends(require("mis.view"))):
    if refresh:
        _CACHE["at"] = 0.0
    return build_dashboard(_flt({"dc": dc, "div": div, "city": city, "reason": reason}))
