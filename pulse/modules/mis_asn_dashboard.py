"""ASN DASHBOARD (16-Dec-2026, user: "and also create dashboard in one liner", then "i want to a dashboard not a report"): a visual
dashboard of the SRM buying portal's ASNs - page /mis/asn-dashboard (mis_ui/pages/asn-dashboard.js), shown inside its V2Pulse report
page (PO COMT > ASN > ASN DASHBOARD, One liner). KPI cards per status, status by DIV, ageing buckets, 30-day trend, top vendors,
hold reasons, ship-to DC; filters DIV / PO TYPE / SHIP TO DC / CITY ZONE; a click on a DIV / DC / vendor bar filters the page.

DATA: the ASN tabs' source (mis_asn_explorers._src over BRONZE.SRM_ASN_HEADER, nightly). One read every 5 minutes keeps, per ASN,
the open statuses (pending / on hold on POs still open in SRM_TNA_REPORT, as the portal counts them; rejected) and the completed ASNs approved in the last 62 days (MTD and the trend), plus the
completed count per DIV x PO TYPE x DC; every filter is then applied in memory, so the page answers at once.
"""
import collections
import datetime
import threading
import time

from fastapi import APIRouter, Depends

from ..iam.context import Ctx
from ..web import require
from .mis_asn_explorers import _OPEN_PO, _read, _src

API = "/api/v1/mis/asn-dashboard"
router = APIRouter(prefix=API)
_LOCK = threading.Lock()
_CACHE = {"at": 0.0, "val": None}
TTL = 300

# pending / on hold only on POs still open in the portal's T&A - SRM's own rule (mis_asn_explorers._OPEN_PO); rejected keeps all
ROWS_WHERE = (f"((((h.STATUS IN ('submitted', 'on_hold') AND {_OPEN_PO}) OR h.STATUS = 'rejected') AND NOT COALESCE(h.COUNTS_AS_ASN_DONE, FALSE))"
              " OR (h.COUNTS_AS_ASN_DONE AND h.APPROVED_AT >= DATEADD('day', -62, CURRENT_TIMESTAMP())))")
COLS = ["ST", "DIV", "SUB_DIV", "PO_TYPE", "SHIP_TO_DC", "CITY_ZONE", "VENDOR_CODE", "VENDOR_NM", "HOLD_REASON", "DISP_QTY",
        "BILL_VALUE", "SUBMITTED_DT", "HELD_DT", "REJECTED_DT", "APPROVED_DT", "TD", "LOADED"]
ROWS_SQL = (f"SELECT IFF(DONE = 1, 'C', DECODE(STATUS, 'SUBMITTED', 'P', 'ON HOLD', 'H', 'R')) AS ST, DIV, SUB_DIV, COALESCE(PO_TYPE, 'NOT GIVEN') AS PO_TYPE,"
            f" SHIP_TO_DC, CITY_ZONE, VENDOR_CODE, VENDOR_NM, NULLIF(TRIM(HOLD_REASON), '') AS HOLD_REASON, COALESCE(DISP_QTY, 0) AS DISP_QTY,"
            f" COALESCE(BILL_VALUE, 0) AS BILL_VALUE, SUBMITTED_DT, HELD_DT, REJECTED_DT, APPROVED_DT, TD,"
            f" TO_VARCHAR(CONVERT_TIMEZONE('Asia/Kolkata', LOADED_AT), 'YYYY-MM-DD HH24:MI') AS LOADED FROM {_src(ROWS_WHERE, 'NULL')}")
DONE_SQL = (f"SELECT DIV, COALESCE(PO_TYPE, 'NOT GIVEN') AS PO_TYPE, SHIP_TO_DC, CITY_ZONE, COUNT(*) AS N, SUM(COALESCE(DISP_QTY, 0)) AS Q"
            f" FROM {_src('h.COUNTS_AS_ASN_DONE', 'NULL')} GROUP BY 1, 2, 3, 4")
FILTERS = [("div", "DIV"), ("po_type", "PO_TYPE"), ("dc", "SHIP_TO_DC"), ("zone", "CITY_ZONE")]
AGE_BUCKETS = [("0-3 DAYS", 0, 3), ("4-7 DAYS", 4, 7), ("8-15 DAYS", 8, 15), ("16-30 DAYS", 16, 30), ("> 30 DAYS", 31, 10 ** 6)]


def _load():
    with _LOCK:
        if _CACHE["val"] is not None and time.time() - _CACHE["at"] < TTL:
            return _CACHE["val"]
        names, raw = _read(ROWS_SQL)
        ix = [names.index(c) for c in COLS]
        rows = [dict(zip(COLS, (r[i] for i in ix))) for r in raw]
        dn, draw = _read(DONE_SQL)
        done = [dict(zip(dn, r)) for r in draw]
        td = max((r["TD"] for r in rows if r["TD"]), default=None) or datetime.date.today()
        loaded = max((r["LOADED"] for r in rows if r["LOADED"]), default="")
        val = {"rows": rows, "done": done, "td": td, "loaded": loaded}
        _CACHE.update(at=time.time(), val=val)
        return val


def _days(a, b):
    return (b - a).days if a and b else None


def _avg(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 1) if xs else None


def _dashboard(data, flt):
    td = data["td"]
    mtd = td.replace(day=1)
    keep = lambda r: all(not v or r.get(c) in v for c, v in flt.items())   # noqa: E731
    rows = [r for r in data["rows"] if keep(r)]
    done = [r for r in data["done"] if keep(r)]
    by = collections.defaultdict(list)
    for r in rows:
        by[r["ST"]].append(r)
    P, H, R, C = by["P"], by["H"], by["R"], by["C"]
    rmtd = [r for r in R if r["REJECTED_DT"] and r["REJECTED_DT"] >= mtd]
    cmtd = [r for r in C if r["APPROVED_DT"] and r["APPROVED_DT"] >= mtd]
    p_age = [_days(r["SUBMITTED_DT"], td) for r in P]
    h_age = [_days(r["HELD_DT"], td) for r in H]
    kpi = {
        "open": {"n": len(P) + len(H), "q": sum(r["DISP_QTY"] for r in P + H), "v": sum(float(r["BILL_VALUE"]) for r in P + H)},
        "pending": {"n": len(P), "q": sum(r["DISP_QTY"] for r in P), "v": sum(float(r["BILL_VALUE"]) for r in P), "age": _avg(p_age),
                    "gt7": sum(1 for a in p_age if a is not None and a > 7)},
        "hold": {"n": len(H), "q": sum(r["DISP_QTY"] for r in H), "v": sum(float(r["BILL_VALUE"]) for r in H), "age": _avg(h_age),
                 "gt30": sum(1 for a in h_age if a is not None and a > 30)},
        "rejected": {"n": len(R), "mtd": len(rmtd), "q": sum(r["DISP_QTY"] for r in R)},
        "completed": {"n": sum(int(r["N"]) for r in done), "mtd": len(cmtd), "q_mtd": sum(r["DISP_QTY"] for r in cmtd),
                      "tat": _avg([_days(r["SUBMITTED_DT"], r["APPROVED_DT"]) for r in cmtd])},
    }

    def group(key, rs_by_status, top=None):
        g = collections.OrderedDict()
        for st, rs in rs_by_status:
            for r in rs:
                k = r.get(key) or "NOT GIVEN"
                g.setdefault(k, {"k": k, "P": 0, "H": 0, "R": 0, "C": 0})[st] += 1
        out = sorted(g.values(), key=lambda x: -(x["P"] + x["H"] + x["R"] + x["C"]))
        return out[:top] if top else out

    by_div = group("DIV", [("P", P), ("H", H), ("R", rmtd), ("C", cmtd)])
    by_dc = group("SHIP_TO_DC", [("P", P), ("H", H)], 12)
    vend = collections.OrderedDict()
    for st, rs in (("P", P), ("H", H)):
        for r in rs:
            v = vend.setdefault(r["VENDOR_CODE"], {"k": r["VENDOR_CODE"], "name": r["VENDOR_NM"], "P": 0, "H": 0, "q": 0, "age": []})
            v[st] += 1
            v["q"] += r["DISP_QTY"]
            v["age"].append(_days(r["SUBMITTED_DT"] if st == "P" else r["HELD_DT"], td))
    vendors = sorted(vend.values(), key=lambda x: (-(x["P"] + x["H"]), -x["q"]))[:10]
    for v in vendors:
        v["age"] = _avg(v["age"])
    reasons = collections.Counter((r["HOLD_REASON"] or "NOT GIVEN").replace("Other: ", "").strip().upper()[:60] for r in H)
    buckets = []
    for lab, lo, hi in AGE_BUCKETS:
        buckets.append({"k": lab, "P": sum(1 for a in p_age if a is not None and lo <= a <= hi),
                        "H": sum(1 for a in h_age if a is not None and lo <= a <= hi)})
    days = [td - datetime.timedelta(days=i) for i in range(29, -1, -1)]
    cnt = lambda rs, c: collections.Counter(r[c] for r in rs if r[c])   # noqa: E731
    sub_c = cnt(rows, "SUBMITTED_DT")
    app_c = cnt(C, "APPROVED_DT")
    rej_c = cnt(R, "REJECTED_DT")
    trend = {"labels": [d.isoformat() for d in days], "submitted": [sub_c.get(d, 0) for d in days],
             "approved": [app_c.get(d, 0) for d in days], "rejected": [rej_c.get(d, 0) for d in days]}
    opts = {k: sorted({r.get(c) for r in data["rows"] if r.get(c)} | {r.get(c) for r in data["done"] if r.get(c)}) for k, c in FILTERS}
    return {"as_of": td.isoformat(), "loaded": data["loaded"], "kpi": kpi, "by_div": by_div, "by_dc": by_dc, "vendors": vendors,
            "reasons": [{"k": k, "n": n} for k, n in reasons.most_common(8)], "ageing": buckets, "trend": trend, "options": opts}


@router.get("")
def dashboard(div: str = "", po_type: str = "", dc: str = "", zone: str = "", refresh: int = 0, ctx: Ctx = Depends(require("mis.view"))):
    if refresh:
        _CACHE["at"] = 0.0
    args = {"div": div, "po_type": po_type, "dc": dc, "zone": zone}
    flt = {c: {x for x in args[k].split("|") if x} for k, c in FILTERS if args[k]}
    return _dashboard(_load(), flt)
