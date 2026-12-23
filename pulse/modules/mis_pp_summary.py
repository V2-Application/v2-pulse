"""PP SAMPLE SUMMARY REPORT (16-Dec-2026, user: "kindly create 2 report and 1 dashboard pp samples on v2pulse ... same like asn"):
the ASN DAILY SUMMARY REPORT's layout for the SRM portal's PP Sample Approval - page /mis/pp-summary (mis_ui/pages/pp-summary.js),
shown inside its report page (PO COMT > PP > PP SAMPLE SUMMARY REPORT).

VIEWS    division     SEGMENT > DIVISION, with SEGMENT and TOTAL rows
         subdivision  SEGMENT > DIVISION > SUB DIVISION
         vendor       one row per vendor (most open POs first)
COLUMNS  STATUS NOW: PO / ART / QTY in each portal tab - NOT SENT, RECEIVED BY V2, APPROVED, REJECTED, ON HOLD, DRAFTS - plus
         NOT SENT PAST GRC (not-sent POs whose GRC date has passed); a TOTAL row equals the portal's cards.
         ACTIVITY for the period (FROM..TO, "Daily" when one day) and MTD (1st of TO's month..TO): POs whose PP was RECEIVED
         (received date, else sent date), APPROVED (approval date) or REJECTED (inspection date) - by their current tab, so a PP
         received and then approved counts under RECEIVED and APPROVED.
SEGMENT  APP = MENS / LADIES / KIDS, GM = HF FW LS HH TA ST TG SF MKT, OTHERS = every other division (CO, FA, CLN ...).
FILTERS  PO TYPE (all by default, as the portal's PP tab), DIV, CITY ZONE.
DATA     the dashboard's rows (mis_pp_dashboard._load over PULSE.V_SRM_PP_ARTICLE_STATUS, SRM push 4 times a day).
"""
import datetime
import io

from fastapi import APIRouter, Depends, Response

from ..iam.context import Ctx
from ..web import require
from .mis_pp_dashboard import _CACHE as _DASH_CACHE, _load

API = "/api/v1/mis/pp-summary"
router = APIRouter(prefix=API)

APP = ["MENS", "LADIES", "KIDS"]
GM = ["HF", "FW", "LS", "HH", "TA", "ST", "TG", "SF", "MKT"]
SEGS = [("APP", "APP (Apparel)"), ("GM", "GM (General Merchandise)"), ("OT", "OTHERS")]
TABS = [("N", "NOT SENT"), ("R", "RECEIVED BY V2"), ("A", "APPROVED"), ("J", "REJECTED"), ("H", "ON HOLD"), ("D", "DRAFTS"),
        ("P", "NOT SENT PAST GRC")]
ACTS = [("recv", "PP RECEIVED"), ("appr", "PP APPROVED"), ("rej", "PP REJECTED")]
FILTERS = [("po_type", "PO_TYPE"), ("div", "DIV"), ("zone", "CITY_ZONE")]


def _seg(div):
    return "APP" if div in APP else "GM" if div in GM else "OT"


def _div_order(div):
    lst = APP if div in APP else GM if div in GM else []
    return (lst.index(div) if div in lst else 99, div)


class _Acc:
    __slots__ = ("pos", "arts", "qty", "act")

    def __init__(self):
        self.pos = {k: set() for k, _l in TABS}
        self.arts = {k: 0 for k, _l in TABS}
        self.qty = {k: 0.0 for k, _l in TABS}
        self.act = {(a, w): set() for a, _l in ACTS for w in "PM"}

    def out(self):
        return {"tabs": {k: {"p": len(self.pos[k]), "a": self.arts[k], "q": round(self.qty[k])} for k, _l in TABS},
                "act": {a: {w: len(self.act[(a, w)]) for w in "PM"} for a, _l in ACTS}}


# 18-Dec-2026 (user: "when i changed date, filter is not working"): once FROM / TO is picked, the STATUS blocks count only the
# articles whose tab date falls in the period - the date the PP got into that tab; NOT SENT (no such date) by its GRC date.
TAB_DATE = {"N": "GRC", "R": "RECV", "A": "APPR", "J": "DECD", "H": "DECD", "D": "RECV", "P": "GRC"}


def _add(acc, r, td, f, t, m0, dated=False):
    keys = [r["ST"]] + (["D"] if r["DR"] else []) + (["P"] if r["ST"] == "N" and r["GRC"] and r["GRC"] < td else [])
    if dated:
        keys = [k for k in keys if r.get(TAB_DATE.get(k)) and f <= r[TAB_DATE[k]] <= t]
    for k in keys:
        if k in acc.pos:
            acc.pos[k].add(r["PO"])
            acc.arts[k] += 1
            acc.qty[k] += float(r["Q"] or 0)
    for a, d, on in (("recv", r["RECV"], r["ST"] in "RAJH"), ("appr", r["APPR"], r["ST"] == "A"), ("rej", r["DECD"], r["ST"] == "J")):
        if on and d:
            if f <= d <= t:
                acc.act[(a, "P")].add(r["PO"])
            if m0 <= d <= t:
                acc.act[(a, "M")].add(r["PO"])


def build(view="division", frm="", to="", po_type="", div="", zone=""):
    data = _load()
    td = data["td"]
    t = datetime.date.fromisoformat(to) if to else td
    f = datetime.date.fromisoformat(frm) if frm else t
    if f > t:
        f, t = t, f
    m0 = t.replace(day=1)
    dated = bool(frm or to)
    flt = {c: {x for x in v.split("|") if x} for (k, c), v in zip(FILTERS, (po_type, div, zone)) if v}
    rows = [r for r in data["rows"] if all(r.get(c) in v for c, v in flt.items())]
    head = {"from": f.isoformat(), "to": t.isoformat(), "mtd_from": m0.isoformat(), "td": td.isoformat(), "loaded": data["loaded"],
            "view": view, "dated": dated, "filters": {"po_type": po_type, "div": div, "zone": zone},
            "options": {k: sorted({r.get(c) for r in data["rows"] if r.get(c)}) for k, c in FILTERS},
            "tabs": [{"k": k, "t": lab} for k, lab in TABS], "acts": [{"k": k, "t": lab} for k, lab in ACTS]}
    accs, names = {}, {}

    def node(key):
        a = accs.get(key)
        if a is None:
            a = accs[key] = _Acc()
        return a

    for r in rows:
        nodes = ["TOTAL"]
        if view == "vendor":
            nodes.append(("v", r["VC"]))
            names[r["VC"]] = r["VN"]
        else:
            nodes += [("seg", _seg(r["DIV"])), ("div", r["DIV"])]
            if view == "subdivision":
                nodes.append(("sub", r["DIV"], r["SUB_DIV"]))
        for k in nodes:
            _add(node(k), r, td, f, t, m0, dated)
    out = [dict(lvl="total", seg="", div="TOTAL", sub="", **node("TOTAL").out())]
    if view == "vendor":
        vs = [k[1] for k in accs if isinstance(k, tuple) and k[0] == "v"]
        def openn(v):
            o = accs[("v", v)].out()["tabs"]
            return o["N"]["p"] + o["R"]["p"] + o["H"]["p"]
        for v in sorted(vs, key=lambda v: (-openn(v), names.get(v) or v)):
            out.append(dict(lvl="div", seg=v, div=names.get(v) or v, sub="", **accs[("v", v)].out()))
        return dict(head, rows=out)
    for seg, seg_lab in SEGS:
        divs = sorted({k[1] for k in accs if isinstance(k, tuple) and k[0] == "div" and _seg(k[1]) == seg}, key=_div_order)
        if not divs:
            continue
        out.append(dict(lvl="seg", seg=seg_lab, div="", sub="", **node(("seg", seg)).out()))
        for d in divs:
            out.append(dict(lvl="div", seg=seg, div=d, sub="", **accs[("div", d)].out()))
            if view == "subdivision":
                for s in sorted(k[2] for k in accs if isinstance(k, tuple) and k[0] == "sub" and k[1] == d):
                    out.append(dict(lvl="sub", seg=seg, div=d, sub=s, **accs[("sub", d, s)].out()))
    return dict(head, rows=out)


@router.get("")
def summary(view: str = "division", frm: str = "", to: str = "", po_type: str = "", div: str = "", zone: str = "",
            refresh: int = 0, ctx: Ctx = Depends(require("mis.view"))):
    if refresh:
        _DASH_CACHE["at"] = 0.0
    return build(view, frm, to, po_type, div, zone)


# ── EXCEL: the page's table, same bands and colours (Calibri, thin black grid, #DDEBF7 headings, peach TOTAL) ──
def _label(d):
    return d.strftime("%d-%b")


def _xlsx(rep):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    ws = wb.active
    ws.title = "PP SAMPLE SUMMARY"
    thin = Side(style="thin", color="000000")
    bd = Border(left=thin, right=thin, top=thin, bottom=thin)
    fill = lambda c: PatternFill("solid", fgColor=c)   # noqa: E731
    hf, hb = Font(name="Calibri", size=9, bold=True), Font(name="Calibri", size=9)
    ctr = Alignment(horizontal="center", vertical="center", wrap_text=True)
    f, t, m0 = (datetime.date.fromisoformat(rep[k]) for k in ("from", "to", "mtd_from"))
    per = f"Daily ({_label(t)})" if f == t else f"Period ({_label(f)} to {_label(t)})"
    mtd = f"MTD ({_label(m0)} to {_label(t)})"
    flt = ", ".join(f"{k.upper().replace('_', ' ')} = {v}" for k, v in rep["filters"].items() if v) or "none"
    ws.append([f"PP SAMPLE SUMMARY REPORT - {rep['view'].upper()} VIEW - status as of {rep['loaded']} IST - activity {per}, {mtd} - filters: {flt}"])
    ws.cell(1, 1).font = Font(name="Calibri", size=11, bold=True)
    r0 = 3
    vendor = rep["view"] == "vendor"
    lead = ["VENDOR CODE", "VENDOR"] if vendor else ["SEGMENT", "DIVISION"] + (["SUB DIVISION"] if rep["view"] == "subdivision" else [])
    nl = len(lead)
    for i, h in enumerate(lead):
        ws.cell(r0, i + 1, h)
        ws.merge_cells(start_row=r0, start_column=i + 1, end_row=r0 + 1, end_column=i + 1)
    col = nl + 1
    yellow = set()
    for tb in rep["tabs"]:
        ws.cell(r0, col, tb["t"])
        ws.merge_cells(start_row=r0, start_column=col, end_row=r0, end_column=col + 2)
        for i, m in enumerate(("PO", "ART", "QTY")):
            ws.cell(r0 + 1, col + i, m)
        if tb["k"] in ("N", "R", "P"):
            yellow.update(range(col, col + 3))
        col += 3
    for ac in rep["acts"]:
        ws.cell(r0, col, ac["t"] + " (POs)")
        ws.merge_cells(start_row=r0, start_column=col, end_row=r0, end_column=col + 1)
        ws.cell(r0 + 1, col, per)
        ws.cell(r0 + 1, col + 1, mtd)
        col += 2
    ncol = col - 1
    for rr in (r0, r0 + 1):
        for cc in range(1, ncol + 1):
            c = ws.cell(rr, cc)
            c.font, c.alignment, c.border = hf, ctr, bd
            c.fill = fill("FFFF00" if rr == r0 and cc in yellow else "DDEBF7")
    for i, x in enumerate(rep["rows"]):
        rr = r0 + 2 + i
        line = [x["seg"], x["div"]] + ([x["sub"]] if rep["view"] == "subdivision" else [])
        if vendor and x["lvl"] == "total":
            line = ["", "TOTAL"]
        for tb in rep["tabs"]:
            v = x["tabs"][tb["k"]]
            line += [v["p"], v["a"], v["q"]]
        for ac in rep["acts"]:
            line += [x["act"][ac["k"]]["P"], x["act"][ac["k"]]["M"]]
        for cc, v in enumerate(line, 1):
            c = ws.cell(rr, cc, v)
            c.border, c.font = bd, hf if x["lvl"] in ("total", "seg") else hb
            c.alignment = Alignment(horizontal="left" if cc <= nl else "right", vertical="center")
            if cc > nl:
                c.number_format = "#,##,##0"
            if x["lvl"] == "total":
                c.fill = fill("FCE4D6")
            elif x["lvl"] == "seg":
                c.fill = fill("E2EFDA")
            elif x["lvl"] == "div" and rep["view"] == "subdivision":
                c.fill = fill("F2F2F2")
    for cc in range(1, ncol + 1):
        ws.column_dimensions[get_column_letter(cc)].width = (30 if vendor and cc == 2 else 14) if cc <= nl else 9
    ws.freeze_panes = ws.cell(r0 + 2, nl + 1)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@router.get("/xlsx")
def summary_xlsx(view: str = "division", frm: str = "", to: str = "", po_type: str = "", div: str = "", zone: str = "",
                 ctx: Ctx = Depends(require("mis.view"))):
    rep = build(view, frm, to, po_type, div, zone)
    name = f"PP_SAMPLE_SUMMARY_{view.upper()}_{rep['to']}.xlsx"
    return Response(_xlsx(rep), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})
