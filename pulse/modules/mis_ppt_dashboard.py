"""PRESENTATION SUMMARY REPORT + PRESENTATION DASHBOARD (22-Dec-2026, user: "create dashboard and summary report also there are 2
summary report Lot Ageing Wise Summary and Process Ageing Wise Summary") - PO COMT > PRESENTATION, next to the PRESENTATION DETAILED
REPORT (mis_ppt_explorers). Pages /mis/ppt-summary (mis_ui/pages/ppt-summary.js) and /mis/ppt-dashboard (pages/ppt-dashboard.js),
shown inside their report pages.

SUMMARY  the buying portal's two summaries on buying.v2retail.net/ppt-routing, pending PPTs only, one table per segment:
         APPS = KIDS / LADIES / MENS (apparel), GM = every other division - as the portal splits them.
         LOT AGEING WISE      DIV > SUB DIV: TD DONE, LOT AGEING 00-03 / 04-07 / > 07 days (since received), TOTAL NO OF CNTS
         PROCESS AGEING WISE  DIV x the 14 routing steps (CRNT_WIP): TOTAL NO PO CNT'S and PROCESS OVER AGEING LOT
                              "Days 04 TO 10" (the portal counts 0-10 days there) / 11 TO 15 / 16 ABOVE (days since the last step)
         Checked 22-Dec-2026 against the live portal: GM lot 1 / 15 / 21 and process 22 / 7 / 8 equal; APPS differs only by
         the PPTs that moved after the 07:00 IST load.
         TD DONE: the copy is taken at 07:00 IST, so "today" has no steps yet - it counts pending PPTs whose last step was done
         on the load day or the day before (PROCESS AGEING <= 1).
DASHBOARD KPI cards (total / pending / done / on hold / rejected), status by DIV, pending lot and process ageing, pending by
         current step, 30-day received / PO created / rejected trend, PPT -> PO days by DIV, top vendors pending;
         filters SEGMENT / DIV / PPT SOURCE / SUBMISSION TYPE.
DATA     PULSE.V_MST_VENDOR_PPT (daily 07:00 IST SRM snapshot, same rows as the portal page), about 5.5k rows read once every
         5 minutes; everything else in memory.
"""
import collections
import datetime
import io
import threading
import time

from fastapi import APIRouter, Depends, Response

from ..iam.context import Ctx
from ..web import require
from .mis_ppt_explorers import SRC, _read

router = APIRouter(prefix="/api/v1/mis/ppt-dashboard")
sum_router = APIRouter(prefix="/api/v1/mis/ppt-summary")
_LOCK = threading.Lock()
_CACHE = {"at": 0.0, "val": None}
TTL = 300

APPS = ("KIDS", "LADIES", "MENS")
SEGS = [("APPS", "APPS"), ("GM", "GM")]
STEPS = ["Vendor Sample Presentation", "Presentation Approval L1 (Division)", "Presentation Approval L2 (Mgmt Committee)",
         "Article Creation", "Details Pending from Vendor — Costing", "Details Pending from Vendor", "Sample Seal",
         "Costing Approval L1 (Division)", "Costing Approval L2 (Cost Committee)", "PO Creation", "PO Approval L1 (Division)",
         "Vendor PO Confirmation", "PO Approval L2 (PO Committee)", "SAP PO Creation"]
LOT_B = [("l03", "00-03 Days", 0, 3), ("l47", "04-07 Days", 4, 7), ("lgt7", "> 07 Days", 8, 10 ** 6)]
PROC_B = [("p10", "Days 04 TO 10", -10 ** 6, 10), ("p15", "Days 11 TO 15", 11, 15), ("p16", "Days 16 ABOVE", 16, 10 ** 6)]
AGE_B = [("0-3 DAYS", 0, 3), ("4-7 DAYS", 4, 7), ("8-15 DAYS", 8, 15), ("16-30 DAYS", 16, 30), ("> 30 DAYS", 31, 10 ** 6)]

ROWS_SQL = f"""SELECT DECODE(p.STATUS, 'PENDING', 'P', 'DONE', 'D', 'ON HOLD', 'H', 'REJECTED', 'J', 'X') AS ST, p.PPT_NUMBER AS PPT,
       COALESCE(NULLIF(p.DIVISION, ''), 'NOT GIVEN') AS DIV, COALESCE(NULLIF(p.SUB_DIVISION, ''), 'NOT GIVEN') AS SUB_DIV,
       DECODE(p.SOURCE, 'PRES', 'VENDOR', 'APP', 'APP', p.SOURCE) AS SRC, UPPER(p.SUBMISSION_TYPE) AS SUB_TYPE,
       LTRIM(p.VENDOR_CODE, '0') AS VC, COALESCE(NULLIF(TRIM(p.VENDOR_NAME), ''), LTRIM(p.VENDOR_CODE, '0')) AS VN,
       p.STEP_NO, p.LOT_AGEING_DAYS AS LOT, p.PROCESS_AGEING_DAYS AS PROC, p.PPT_REC_DATE AS REC, p.PO_DATE AS PO_DT,
       TRY_TO_DATE(LEFT(p.LAST_UPDATE, 10)) AS UPD, p.LAST_REFRESHED AS LOADED,
       CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS TD
FROM {SRC} p"""
FILTERS = [("seg", "SEG"), ("div", "DIV"), ("source", "SRC"), ("sub_type", "SUB_TYPE")]


def _seg(div):
    return "APPS" if div in APPS else "GM"


def _load():
    with _LOCK:
        if _CACHE["val"] is not None and time.time() - _CACHE["at"] < TTL:
            return _CACHE["val"]
        names, raw = _read(ROWS_SQL)
        rows = [dict(zip(names, r)) for r in raw]
        for r in rows:
            r["SEG"] = _seg(r["DIV"])
        td = max((r["TD"] for r in rows if r["TD"]), default=None) or datetime.date.today()
        loaded = max((r["LOADED"] for r in rows if r["LOADED"]), default="")
        val = {"rows": rows, "td": td, "loaded": str(loaded).replace(" IST", "")}
        _CACHE.update(at=time.time(), val=val)
        return val


def _flt(args):
    return {c: {x for x in (args.get(k) or "").split("|") if x} for k, c in FILTERS if args.get(k)}


def _keep(rows, flt):
    return [r for r in rows if all(r.get(c) in v for c, v in flt.items())]


def _in(v, lo, hi):
    return v is not None and lo <= v <= hi


# ---------------------------------------------------------------------------------------------------- summary (two tables)
def build_summary(seg="", div="", source="", sub_type=""):
    data = _load()
    flt = _flt({"seg": seg, "div": div, "source": source, "sub_type": sub_type})
    pend = [r for r in _keep(data["rows"], flt) if r["ST"] == "P"]
    lot, proc = [], []
    for sk, st in SEGS:
        rs = [r for r in pend if r["SEG"] == sk]
        if not rs and flt.get("SEG") and sk not in flt["SEG"]:
            continue
        divs = sorted({r["DIV"] for r in rs})

        def lcounts(xs):
            c = {"td": sum(1 for r in xs if r["PROC"] is not None and r["PROC"] <= 1), "n": len(xs)}
            for k, _l, lo, hi in LOT_B:
                c[k] = sum(1 for r in xs if _in(r["LOT"], lo, hi))
            return c

        def pcounts(xs):
            c = {"n": len(xs)}
            for k, _l, lo, hi in PROC_B:
                c[k] = sum(1 for r in xs if _in(r["PROC"], lo, hi))
            return c

        lrows = [dict(lcounts(rs), lvl="total", div="Total", sub="")]
        for d in divs:
            for j, s in enumerate(sorted({r["SUB_DIV"] for r in rs if r["DIV"] == d})):
                lrows.append(dict(lcounts([r for r in rs if r["DIV"] == d and r["SUB_DIV"] == s]), lvl="sub", div=d, sub=s, first=j == 0))
        prows = [dict(pcounts(rs), lvl="total", div="Total", step="")]
        for d in divs:
            for i, nm in enumerate(STEPS, 1):
                prows.append(dict(pcounts([r for r in rs if r["DIV"] == d and r["STEP_NO"] == i]), lvl="step", div=d,
                                  step=f"#{i} {nm}", first=i == 1))
        lot.append({"k": sk, "t": st, "n": len(rs), "rows": lrows})
        proc.append({"k": sk, "t": st, "n": len(rs), "rows": prows})
    opts = {k: sorted({r.get(c) for r in data["rows"] if r.get(c)}) for k, c in FILTERS}
    return {"as_of": data["td"].isoformat(), "loaded": data["loaded"], "pending": len(pend), "lot": lot, "proc": proc,
            "lot_b": [{"k": k, "t": t} for k, t, _a, _b in LOT_B], "proc_b": [{"k": k, "t": t} for k, t, _a, _b in PROC_B],
            "filters": {"seg": seg, "div": div, "source": source, "sub_type": sub_type}, "options": opts}


@sum_router.get("")
def summary(seg: str = "", div: str = "", source: str = "", sub_type: str = "", refresh: int = 0,
            ctx: Ctx = Depends(require("mis.view"))):
    if refresh:
        _CACHE["at"] = 0.0
    return build_summary(seg, div, source, sub_type)


def _xlsx(rep):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    thin = Side(style="thin", color="000000")
    bd = Border(left=thin, right=thin, top=thin, bottom=thin)
    fill = lambda c: PatternFill("solid", fgColor=c)   # noqa: E731
    hf, hb = Font(name="Calibri", size=9, bold=True), Font(name="Calibri", size=9)
    ctr = Alignment(horizontal="center", vertical="center", wrap_text=True)
    flt = ", ".join(f"{k.upper().replace('_', ' ')} = {v}" for k, v in rep["filters"].items() if v) or "none"
    wb = Workbook()
    for idx, (key, title) in enumerate((("lot", "LOT AGEING WISE SUMMARY"), ("proc", "PROCESS AGEING WISE SUMMARY"))):
        ws = wb.active if idx == 0 else wb.create_sheet()
        ws.title = title[:31]
        ws.append([f"PRESENTATION SUMMARY REPORT - {title} - {rep['pending']} pending PPTs - data as of {rep['loaded']} IST - filters: {flt}"])
        ws.cell(1, 1).font = Font(name="Calibri", size=11, bold=True)
        r = 3
        bk = rep["lot_b"] if key == "lot" else rep["proc_b"]
        for sec in rep[key]:
            ws.cell(r, 1, f"{sec['t']} · {sec['n']} PENDING").font = hf
            r += 1
            if key == "lot":
                heads = ["DIV", "SUB DIV", "TD DONE"] + [b["t"] for b in bk] + ["TOTAL NO OF CNTS"]
                band, b0 = "LOT AGEING", 4
            else:
                heads = ["DIV", "CRNT_WIP", "TOTAL NO PO CNT'S"] + [b["t"] for b in bk]
                band, b0 = "PROCESS OVER AGEING LOT", 4
            for c, h in enumerate(heads, 1):   # bucket columns: band on top, bucket below; the others span both rows
                if b0 <= c < b0 + len(bk):
                    ws.cell(r + 1, c, h)
                else:
                    ws.cell(r, c, h)
                    ws.merge_cells(start_row=r, start_column=c, end_row=r + 1, end_column=c)
            ws.cell(r, b0, band)
            ws.merge_cells(start_row=r, start_column=b0, end_row=r, end_column=b0 + len(bk) - 1)
            for rr in (r, r + 1):
                for c in range(1, len(heads) + 1):
                    x = ws.cell(rr, c)
                    x.font, x.alignment, x.border = hf, ctr, bd
                    x.fill = fill("FCE4D6" if b0 <= c < b0 + len(bk) else "DDEBF7")
            r += 2
            for row in sec["rows"]:
                if key == "lot":
                    vals = [row["div"] if row["lvl"] == "total" or row.get("first") else "", row["sub"], row["td"]] + \
                           [row[b["k"]] for b in bk] + [row["n"]]
                else:
                    vals = [row["div"] if row["lvl"] == "total" or row.get("first") else "", row["step"], row["n"]] + [row[b["k"]] for b in bk]
                for c, v in enumerate(vals, 1):
                    x = ws.cell(r, c, (v or None) if c > 2 else v)
                    x.border, x.font = bd, hf if row["lvl"] == "total" else hb
                    x.alignment = Alignment(horizontal="left" if c <= 2 else "center", vertical="center")
                    if row["lvl"] == "total":
                        x.fill = fill("FFF2CC")
                r += 1
            r += 1
        ws.column_dimensions["A"].width = 12
        ws.column_dimensions["B"].width = 44 if key == "proc" else 14
        for col in "CDEFG":
            ws.column_dimensions[col].width = 16
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@sum_router.get("/xlsx")
def summary_xlsx(seg: str = "", div: str = "", source: str = "", sub_type: str = "", ctx: Ctx = Depends(require("mis.view"))):
    rep = build_summary(seg, div, source, sub_type)
    name = f"PRESENTATION_SUMMARY_{rep['as_of']}.xlsx"
    return Response(_xlsx(rep), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


# ---------------------------------------------------------------------------------------------------- dashboard
def _avg(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 1) if xs else None


def build_dashboard(flt):
    data = _load()
    td = data["td"]
    mtd = td.replace(day=1)
    rows = _keep(data["rows"], flt)
    by = collections.defaultdict(list)
    for r in rows:
        by[r["ST"]].append(r)
    P, D, H, J = by["P"], by["D"], by["H"], by["J"]
    dm = [r for r in D if r["PO_DT"] and r["PO_DT"] >= mtd]
    jm = [r for r in J if r["UPD"] and r["UPD"] >= mtd]
    kpi = {"total": len(rows),
           "pending": {"n": len(P), "lot": _avg(r["LOT"] for r in P), "gt7": sum(1 for r in P if (r["LOT"] or 0) > 7),
                       "proc": _avg(r["PROC"] for r in P)},
           "done": {"n": len(D), "mtd": len(dm), "tat": _avg(r["LOT"] for r in dm)},
           "hold": {"n": len(H), "age": _avg((td - r["REC"]).days for r in H if r["REC"])},
           "rejected": {"n": len(J), "mtd": len(jm)}}
    g = collections.OrderedDict()
    for r in rows:
        x = g.setdefault(r["DIV"], {"k": r["DIV"], "P": 0, "D": 0, "H": 0, "J": 0})
        if r["ST"] in x:
            x[r["ST"]] += 1
    by_div = sorted(g.values(), key=lambda x: -(x["P"] + x["D"] + x["H"] + x["J"]))
    lot = [{"k": lab, "n": sum(1 for r in P if _in(r["LOT"], lo, hi))} for lab, lo, hi in AGE_B]
    proc = [{"k": lab, "n": sum(1 for r in P if _in(r["PROC"], lo, hi))} for lab, lo, hi in AGE_B]
    steps = collections.Counter(r["STEP_NO"] for r in P if r["STEP_NO"])
    by_step = [{"k": f"#{i} {nm}", "n": steps.get(i, 0)} for i, nm in enumerate(STEPS, 1) if steps.get(i)]
    tat = collections.defaultdict(list)
    for r in D:
        if r["LOT"] is not None:
            tat[r["DIV"]].append(r["LOT"])
    tat_div = sorted(({"k": k, "n": round(sum(v) / len(v), 1), "c": len(v)} for k, v in tat.items()), key=lambda x: -x["c"])[:12]
    vend = {}
    for r in P + H:
        v = vend.setdefault(r["VC"], {"k": r["VC"], "name": r["VN"], "P": 0, "H": 0, "gt7": 0, "lot": []})
        v["P" if r["ST"] == "P" else "H"] += 1
        if r["ST"] == "P":
            v["lot"].append(r["LOT"])
            v["gt7"] += 1 if (r["LOT"] or 0) > 7 else 0
    vendors = sorted(({"k": v["k"], "name": v["name"], "P": v["P"], "H": v["H"], "gt7": v["gt7"], "lot": _avg(v["lot"])}
                      for v in vend.values()), key=lambda x: (-(x["P"] + x["H"]), -(x["lot"] or 0)))[:10]
    days = [td - datetime.timedelta(days=i) for i in range(29, -1, -1)]

    def daily(rs, col):
        c = collections.Counter(r[col] for r in rs if r[col])
        return [c.get(d, 0) for d in days]

    trend = {"labels": [d.isoformat() for d in days], "received": daily(rows, "REC"), "po": daily(D, "PO_DT"), "rejected": daily(J, "UPD")}
    opts = {k: sorted({r.get(c) for r in data["rows"] if r.get(c)}) for k, c in FILTERS}
    return {"as_of": td.isoformat(), "loaded": data["loaded"], "kpi": kpi, "by_div": by_div, "lot": lot, "proc": proc,
            "by_step": by_step, "tat_div": tat_div, "vendors": vendors, "trend": trend, "options": opts}


@router.get("")
def dashboard(seg: str = "", div: str = "", source: str = "", sub_type: str = "", refresh: int = 0,
              ctx: Ctx = Depends(require("mis.view"))):
    if refresh:
        _CACHE["at"] = 0.0
    return build_dashboard(_flt({"seg": seg, "div": div, "source": source, "sub_type": sub_type}))
