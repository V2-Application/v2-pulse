"""ASN DAILY SUMMARY REPORT (16-Dec-2026, user: "create summary report also" with a screenshot of the SRM portal's Operations >
ASN > ASN Daily Report). The same report in V2Pulse - page /mis/asn-summary (mis_ui/pages/asn-summary.js), shown inside its
report page (PO COMT > ASN > ASN DAILY SUMMARY REPORT).

VIEWS (as the portal):
    division      SEGMENT > DIVISION, with SEGMENT and TOTAL rows
    subdivision   SEGMENT > DIVISION > SUB DIVISION
    user          who actioned ASNs: APPROVED / REJECTED / PUT ON HOLD / HOLD RESOLVED (staff actions only, one per ASN x
                  action x person x day - the portal logs every staff action twice, "ASN Approved" + "Status changed ...")

COLUMNS (division views), each for the period (FROM..TO, "Daily" when one day) and MTD (1st of TO's month..TO): ASN / QTY / VAL of
    ASN DONE              ASNs approved in the window (APPROVAL_DATE_IST), QTY = LINE_QTY, VAL = INVOICE_VALUE (Rs lakh)
    WITHOUT BC / QC / STD CARTON / GREY KIMBLE   of those, the ASNs whose QC checklist (SRM_ASN_CHECKLIST) has ASN_BARCODE /
                          ASN_PP_SEALER_SAMPLE / ASN_STANDARD_CARTON / ASN_KIMBLE_COLOUR marked Fail
    WITHOUT HU            of those, the ASNs whose packing list was not made through SAP (SAP_PACKING_LIST false), + ASN % / QTY %
Checked against the portal for 01..15-Dec (BULK): ASN DONE / QTY / VAL per division equal (FW 26 / 158.45 L, HF 47 / 195.43 L ...).

SEGMENT: APP = MENS / LADIES / KIDS, Non-Trading = OTHER, GM = every other division (portal order HF FW LS HH TA ST TG SF MKT).
FILTERS: PO TYPE (opens on BULK, as the portal), RDC, DIV. DATA: BRONZE.SRM_ASN_HEADER / _CHECKLIST / _ACTION, loaded nightly
(archived ASNs left out), so the latest day is yesterday - the page opens on the last approval date in the data.
"""
import datetime
import io
import threading
import time

from fastapi import APIRouter, Depends, Response

from ..iam.context import Ctx
from ..web import require
from .mis_asn_explorers import B, _read

API = "/api/v1/mis/asn-summary"
router = APIRouter(prefix=API)
_LOCK = threading.Lock()
_CACHE = {}
TTL = 300

APP = ["MENS", "LADIES", "KIDS"]
GM = ["HF", "FW", "LS", "HH", "TA", "ST", "TG", "SF", "MKT"]
SEGS = [("APP", "APP (Apparel)"), ("GM", "GM (General Merchandise)"), ("NT", "Non-Trading (Others)")]
CHECKS = [("bc", "WITHOUT BC", "ASN_BARCODE"), ("qc", "WITHOUT QC", "ASN_PP_SEALER_SAMPLE"),
          ("sc", "WITHOUT STD CARTON", "ASN_STANDARD_CARTON"), ("gk", "WITHOUT GREY KIMBLE", "ASN_KIMBLE_COLOUR")]
ACTIONS = [("approved", "APPROVED"), ("rejected", "REJECTED"), ("on_hold", "PUT ON HOLD"), ("hold_resolved", "HOLD RESOLVED")]

_FLAGS = ", ".join(f"MAX(IFF(ITEM_CODE = '{code}' AND STATUS = 'Fail', 1, 0)) AS {k.upper()}" for k, _l, code in CHECKS)
DONE_SQL = f"""
WITH h AS (SELECT ASN_ID, COALESCE(NULLIF(DIVISION, ''), 'NOT GIVEN') AS DIV, COALESCE(NULLIF(SUB_DIVISION, ''), 'NOT GIVEN') AS SUB,
                  COALESCE(NULLIF(RDC, ''), 'NOT GIVEN') AS RDC, COALESCE(PO_TYPE, 'NOT GIVEN') AS PO_TYPE, COALESCE(LINE_QTY, 0) AS Q,
                  COALESCE(INVOICE_VALUE, 0) AS V, COALESCE(SAP_PACKING_LIST, FALSE) AS HU, APPROVAL_DATE_IST AS D
           FROM {B}SRM_ASN_HEADER WHERE NOT COALESCE(IS_ARCHIVED, FALSE) AND APPROVAL_DATE_IST BETWEEN %(a)s AND %(b)s),
c AS (SELECT ASN_ID, {_FLAGS} FROM {B}SRM_ASN_CHECKLIST WHERE ASN_ID IN (SELECT ASN_ID FROM h) GROUP BY 1)
SELECT h.DIV, h.SUB, h.RDC, h.PO_TYPE, h.Q, h.V, h.HU, h.D, COALESCE(c.BC, 0) AS BC, COALESCE(c.QC, 0) AS QC, COALESCE(c.SC, 0) AS SC,
       COALESCE(c.GK, 0) AS GK FROM h LEFT JOIN c ON c.ASN_ID = h.ASN_ID"""
ACT_SQL = f"""
SELECT x.ASN_ID, x.ACTION, COALESCE(NULLIF(TRIM(x.ACTOR_KEY), ''), 'NOT GIVEN') AS WHO, x.ACTION_DATE_IST AS D,
       MAX(IFF(CONTAINS(x.ACTOR_NAME, '@'), NULL, NULLIF(TRIM(x.ACTOR_NAME), ''))) AS NM,
       COALESCE(NULLIF(h.DIVISION, ''), 'NOT GIVEN') AS DIV, COALESCE(NULLIF(h.RDC, ''), 'NOT GIVEN') AS RDC,
       COALESCE(h.PO_TYPE, 'NOT GIVEN') AS PO_TYPE, COALESCE(h.LINE_QTY, 0) AS Q
FROM {B}SRM_ASN_ACTION x JOIN {B}SRM_ASN_HEADER h ON h.ASN_ID = x.ASN_ID
WHERE x.IS_STAFF_ACTOR AND x.ACTION IN ('approved', 'rejected', 'on_hold', 'hold_resolved')
  AND NOT COALESCE(h.IS_ARCHIVED, FALSE) AND x.ACTION_DATE_IST BETWEEN %(a)s AND %(b)s
GROUP BY 1, 2, 3, 4, 6, 7, 8, 9"""
META_SQL = f"""SELECT COALESCE(NULLIF(DIVISION, ''), 'NOT GIVEN') AS DIV, COALESCE(NULLIF(SUB_DIVISION, ''), 'NOT GIVEN') AS SUB,
       MAX(APPROVAL_DATE_IST) AS LAST_D, TO_VARCHAR(CONVERT_TIMEZONE('Asia/Kolkata', MAX(LOADED_AT)), 'YYYY-MM-DD HH24:MI') AS LOADED,
       ARRAY_UNIQUE_AGG(COALESCE(NULLIF(RDC, ''), 'NOT GIVEN')) AS RDCS, ARRAY_UNIQUE_AGG(COALESCE(PO_TYPE, 'NOT GIVEN')) AS PTS
FROM {B}SRM_ASN_HEADER WHERE NOT COALESCE(IS_ARCHIVED, FALSE) GROUP BY 1, 2"""


def _cached(key, fn):
    with _LOCK:
        hit = _CACHE.get(key)
        if hit and time.time() - hit[0] < TTL:
            return hit[1]
    val = fn()
    with _LOCK:
        if len(_CACHE) > 64:
            _CACHE.clear()
        _CACHE[key] = (time.time(), val)
    return val


def _rows(sql, params):
    names, raw = _read(sql, params)
    return [dict(zip(names, r)) for r in raw]


def _arr(v):
    if isinstance(v, str):
        import json
        try:
            v = json.loads(v)
        except ValueError:
            v = []
    return [x for x in (v or []) if x]


def _meta():
    def load():
        rows = _rows(META_SQL, None)
        last = max((r["LAST_D"] for r in rows if r["LAST_D"]), default=None)
        rdcs, pts, pairs = set(), set(), set()
        for r in rows:
            rdcs.update(_arr(r["RDCS"]))
            pts.update(_arr(r["PTS"]))
            pairs.add((r["DIV"], r["SUB"]))
        return {"last": last, "loaded": max((r["LOADED"] or "" for r in rows), default=""), "rdcs": sorted(rdcs),
                "po_types": sorted(pts), "pairs": sorted(pairs), "divs": sorted({d for d, _s in pairs})}
    return _cached(("meta",), load)


def _seg(div):
    return "APP" if div in APP else "NT" if div in ("OTHER", "NON-TRADING", "NON_TRADING") else "GM"


def _div_order(div):
    seg = _seg(div)
    lst = APP if seg == "APP" else GM if seg == "GM" else []
    return (lst.index(div) if div in lst else 99, div)


def _blank():
    z = {"n": 0, "q": 0, "v": 0.0}
    d = {"done": dict(z), "hu": dict(z)}
    for k, _l, _c in CHECKS:
        d[k] = dict(z)
    return d


def _add(acc, r):
    q, v = int(r["Q"] or 0), float(r["V"] or 0)
    for key, on in [("done", True), ("hu", not r["HU"])] + [(k, bool(r[k.upper()])) for k, _l, _c in CHECKS]:
        if on:
            acc[key]["n"] += 1
            acc[key]["q"] += q
            acc[key]["v"] += v


def _pct(acc):
    d = acc["done"]
    acc["hu"]["pn"] = round(100.0 * acc["hu"]["n"] / d["n"], 1) if d["n"] else None
    acc["hu"]["pq"] = round(100.0 * acc["hu"]["q"] / d["q"], 1) if d["q"] else None
    return acc


def _window(frm, to, meta):
    last = meta["last"] or datetime.date.today()
    t = datetime.date.fromisoformat(to) if to else last
    f = datetime.date.fromisoformat(frm) if frm else t
    if f > t:
        f, t = t, f
    return f, t, t.replace(day=1)


def _keep(flt):
    return lambda r: all(not v or r.get(c) in v for c, v in flt.items())   # noqa: E731


def build(view="division", frm="", to="", po_type="BULK", rdc="", div=""):
    meta = _meta()
    f, t, m0 = _window(frm, to, meta)
    a = min(f, m0)
    flt = {c: {x for x in v.split("|") if x} for c, v in (("PO_TYPE", po_type), ("RDC", rdc), ("DIV", div)) if v}
    keep = _keep(flt)
    head = {"from": f.isoformat(), "to": t.isoformat(), "mtd_from": m0.isoformat(), "last": meta["last"].isoformat() if meta["last"] else None,
            "loaded": meta["loaded"], "view": view, "options": {"po_type": meta["po_types"], "rdc": meta["rdcs"], "div": meta["divs"]},
            "filters": {"po_type": po_type, "rdc": rdc, "div": div}}
    if view == "user":
        rows = [r for r in _cached(("act", a, t), lambda: _rows(ACT_SQL, {"a": a, "b": t})) if keep(r)]
        users, names = {}, {}
        for r in rows:   # one line per portal login (ACTOR_KEY); shown by its own name when the log has a proper one
            nm = r["NM"] or ""
            if nm and "@" not in nm and nm != nm.upper() and nm != nm.lower():
                names[r["WHO"]] = nm
        for r in rows:
            u = users.setdefault(r["WHO"], {"k": names.get(r["WHO"], r["WHO"]), "P": {k: {"n": 0, "q": 0} for k, _l in ACTIONS},
                                            "M": {k: {"n": 0, "q": 0} for k, _l in ACTIONS}})
            for win, on in (("P", f <= r["D"] <= t), ("M", m0 <= r["D"] <= t)):
                if on:
                    u[win][r["ACTION"]]["n"] += 1
                    u[win][r["ACTION"]]["q"] += int(r["Q"] or 0)
        out = sorted(users.values(), key=lambda u: (-sum(x["n"] for x in u["P"].values()), -sum(x["n"] for x in u["M"].values()), u["k"].lower()))
        out = [u for u in out if any(x["n"] for x in u["M"].values()) or any(x["n"] for x in u["P"].values())]
        tot = {"k": "TOTAL", "P": {k: {"n": sum(u["P"][k]["n"] for u in out), "q": sum(u["P"][k]["q"] for u in out)} for k, _l in ACTIONS},
               "M": {k: {"n": sum(u["M"][k]["n"] for u in out), "q": sum(u["M"][k]["q"] for u in out)} for k, _l in ACTIONS}}
        return dict(head, actions=[{"k": k, "t": lab} for k, lab in ACTIONS], users=[tot] + out)
    data = [r for r in _cached(("done", a, t), lambda: _rows(DONE_SQL, {"a": a, "b": t})) if keep(r)]
    sub = view == "subdivision"
    divs = flt.get("DIV")
    keys = {}
    if not sub:   # the portal's fixed division list, so a day without ASNs still shows its rows; others appear with data
        for d in APP + GM:
            if not divs or d in divs:
                keys.setdefault((d, ""), None)
    acc = {"TOTAL": {"P": _blank(), "M": _blank()}}
    for r in data:
        k = (r["DIV"], r["SUB"] if sub else "")
        keys.setdefault(k, None)
        for win, on in (("P", f <= r["D"] <= t), ("M", m0 <= r["D"] <= t)):
            if not on:
                continue
            for node in ("TOTAL", ("seg", _seg(r["DIV"])), ("div", r["DIV"]), k if sub else None):
                if node is None:
                    continue
                _add(acc.setdefault(node, {"P": _blank(), "M": _blank()})[win], r)
    get = lambda node: {w: _pct(v) for w, v in acc.get(node, {"P": _blank(), "M": _blank()}).items()}   # noqa: E731
    out = [dict(lvl="total", seg="-", div="TOTAL", sub="", **get("TOTAL"))]
    for seg, seg_lab in SEGS:
        sdivs = sorted({d for d, _s in keys if _seg(d) == seg}, key=_div_order)
        if not sdivs:
            continue
        out.append(dict(lvl="seg", seg=seg_lab, div="", sub="", **get(("seg", seg))))
        for d in sdivs:
            out.append(dict(lvl="div", seg=seg, div="Non-Trading" if seg == "NT" and d == "OTHER" else d, sub="", **get(("div", d))))
            if sub:
                for s in sorted(s for dd, s in keys if dd == d):
                    out.append(dict(lvl="sub", seg=seg, div=d, sub=s, **get((d, s))))
    return dict(head, checks=[{"k": k, "t": lab} for k, lab, _c in CHECKS], rows=out)


@router.get("")
def summary(view: str = "division", frm: str = "", to: str = "", po_type: str = "BULK", rdc: str = "", div: str = "",
            refresh: int = 0, ctx: Ctx = Depends(require("mis.view"))):
    if refresh:
        with _LOCK:
            _CACHE.clear()
    return build(view, frm, to, po_type, rdc, div)


# ── EXCEL: the page's table, same bands and colours (Calibri, thin black grid, #DDEBF7 headings, peach TOTAL) ──
def _label(d):
    return d.strftime("%d-%b")


def _xlsx(rep):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    ws = wb.active
    ws.title = "ASN DAILY SUMMARY"
    thin = Side(style="thin", color="000000")
    bd = Border(left=thin, right=thin, top=thin, bottom=thin)
    fill = lambda c: PatternFill("solid", fgColor=c)   # noqa: E731
    hf, hb = Font(name="Calibri", size=9, bold=True), Font(name="Calibri", size=9)
    ctr = Alignment(horizontal="center", vertical="center", wrap_text=True)
    f, t, m0 = (datetime.date.fromisoformat(rep[k]) for k in ("from", "to", "mtd_from"))
    per = f"Daily ({_label(t)})" if f == t else f"Period ({_label(f)} to {_label(t)})"
    mtd = f"MTD ({_label(m0)} to {_label(t)})"
    flt = ", ".join(f"{k.upper().replace('_', ' ')} = {v}" for k, v in rep["filters"].items() if v) or "none"
    ws.append([f"ASN DAILY SUMMARY REPORT - {rep['view'].upper()} VIEW - {per}, {mtd} - filters: {flt} - data as of {rep['loaded']} IST"])
    ws.cell(1, 1).font = Font(name="Calibri", size=11, bold=True)
    r0 = 3
    if rep["view"] == "user":
        lead = ["USER"]
        bands = [(a["t"], a["k"], ["ASN", "QTY"]) for a in rep["actions"]]
        rows = [[u["k"]] + [u[w][a["k"]][m] for a in rep["actions"] for w in ("P", "M") for m in ("n", "q")] for u in rep["users"]]
        lv = ["total"] + ["div"] * (len(rows) - 1)
    else:
        lead = ["SEGMENT", "DIVISION"] + (["SUB DIVISION"] if rep["view"] == "subdivision" else [])
        bands = [("ASN DONE", "done", ["ASN", "QTY", "VAL (L)"])] + [(c["t"], c["k"], ["ASN", "QTY", "VAL (L)"]) for c in rep["checks"]] \
            + [("WITHOUT HU", "hu", ["ASN", "ASN %", "QTY", "QTY %"])]
        rows, lv = [], []
        for x in rep["rows"]:
            line = [x["seg"], x["div"]] + ([x["sub"]] if rep["view"] == "subdivision" else [])
            for _t, k, ms in bands:
                for w in ("P", "M"):
                    c = x[w][k]
                    line += [c["n"], c.get("pn"), c["q"], c.get("pq")] if k == "hu" else [c["n"], c["q"], round(c["v"] / 1e5, 2)]
            rows.append(line)
            lv.append(x["lvl"])
    nl = len(lead)
    col = nl + 1
    for i, h in enumerate(lead):
        ws.cell(r0, i + 1, h)
        ws.merge_cells(start_row=r0, start_column=i + 1, end_row=r0 + 2, end_column=i + 1)
    for title, _k, ms in bands:
        ws.cell(r0, col, title)
        ws.merge_cells(start_row=r0, start_column=col, end_row=r0, end_column=col + 2 * len(ms) - 1)
        for j, w in enumerate((per, mtd)):
            ws.cell(r0 + 1, col + j * len(ms), w)
            ws.merge_cells(start_row=r0 + 1, start_column=col + j * len(ms), end_row=r0 + 1, end_column=col + (j + 1) * len(ms) - 1)
            for i, m in enumerate(ms):
                ws.cell(r0 + 2, col + j * len(ms) + i, m)
        col += 2 * len(ms)
    ncol = col - 1
    for rr in range(r0, r0 + 3):
        for cc in range(1, ncol + 1):
            c = ws.cell(rr, cc)
            c.font, c.alignment, c.border = hf, ctr, bd
            c.fill = fill("FFFF00" if rr == r0 and cc > nl and cc <= nl + 6 else "DDEBF7")
    for i, line in enumerate(rows):
        rr = r0 + 3 + i
        for cc, v in enumerate(line, 1):
            c = ws.cell(rr, cc, v if v not in (None,) else "-")
            c.border, c.font = bd, hf if lv[i] in ("total", "seg") else hb
            c.alignment = Alignment(horizontal="left" if cc <= nl else "right", vertical="center")
            if cc > nl and isinstance(v, (int, float)):
                c.number_format = "#,##0.00" if isinstance(v, float) else "#,##,##0"
            if lv[i] == "total":
                c.fill = fill("FCE4D6")
            elif lv[i] == "seg":
                c.fill = fill("E2EFDA")
            elif lv[i] == "div" and rep["view"] == "subdivision":
                c.fill = fill("F2F2F2")
    for cc in range(1, ncol + 1):
        ws.column_dimensions[get_column_letter(cc)].width = 26 if cc <= nl and rep["view"] == "user" else 14 if cc <= nl else 9
    ws.freeze_panes = ws.cell(r0 + 3, nl + 1)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@router.get("/xlsx")
def summary_xlsx(view: str = "division", frm: str = "", to: str = "", po_type: str = "BULK", rdc: str = "", div: str = "",
                 ctx: Ctx = Depends(require("mis.view"))):
    rep = build(view, frm, to, po_type, rdc, div)
    name = f"ASN_DAILY_SUMMARY_{view.upper()}_{rep['to']}.xlsx"
    return Response(_xlsx(rep), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})
