"""PP SAMPLE DASHBOARD (16-Dec-2026, user: "kindly create 2 report and 1 dashboard pp samples on v2pulse ... same like asn"): the SRM
portal's PP Sample Approval at a glance - page /mis/pp-dashboard (mis_ui/pages/pp-dashboard.js), shown inside its V2Pulse report
page (PO COMT > PP > PP SAMPLE DASHBOARD). KPI cards per portal tab (POs + articles, like the portal's cards), status by DIV,
received ageing, not sent vs GRC date, 30-day received / approved / rejected trend, top vendors pending, rejection reasons;
filters DIV / SUB DIV / PO TYPE / CITY ZONE; a click on a DIV or vendor filters the page.

DATA: PULSE.V_SRM_PP_ARTICLE_STATUS (latest snapshot of the SRM push, 4 loads a day; see mis_pp_explorers). One read every 5 minutes
keeps every PO x article (about 26k rows); the filters are applied in memory.
"""
import collections
import datetime
import threading
import time

from fastapi import APIRouter, Depends

from ..iam.context import Ctx
from ..web import require
from .mis_pp_explorers import B, PO_TYPE_SQL, PRE_DISPATCH, SRC, _read

API = "/api/v1/mis/pp-dashboard"
router = APIRouter(prefix=API)
_LOCK = threading.Lock()
_CACHE = {"at": 0.0, "val": None}
TTL = 300

ROWS_SQL = f"""
WITH cz AS (SELECT UPPER(TRIM(VND_CITY)) C, MAX(ZONE) Z FROM {B}SRM_SEED_CITY_ZONE GROUP BY 1)
SELECT DECODE(p.TAB_STATUS, 'NOT_SENT', 'N', 'RECEIVED_BY_V2', 'R', 'APPROVED', 'A', 'REJECTED', 'J', 'ON_HOLD', 'H', 'X') AS ST,
       IFF(p.IS_DRAFT, 1, 0) AS DR, p.PO_NUMBER AS PO, COALESCE(p.DIVISION, 'NOT GIVEN') AS DIV,
       COALESCE(p.SUB_DIVISION, 'NOT GIVEN') AS SUB_DIV, {PO_TYPE_SQL} AS PO_TYPE, COALESCE(cz.Z, 'NOT GIVEN') AS CITY_ZONE,
       LTRIM(p.VENDOR_CODE, '0') AS VC, COALESCE(p.VENDOR_NAME, LTRIM(p.VENDOR_CODE, '0')) AS VN, COALESCE(p.QTY, 0) AS Q,
       TRY_TO_DATE(p.GRC_DEL_DT_RAW, 'DD.MM.YYYY') AS GRC,
       CONVERT_TIMEZONE('Asia/Kolkata', COALESCE(p.RECEIVED_AT, p.PP_SENT_AT))::DATE AS RECV,
       CONVERT_TIMEZONE('Asia/Kolkata', COALESCE(p.PP_APPROVED_AT, p.INSPECTED_AT))::DATE AS APPR,
       CONVERT_TIMEZONE('Asia/Kolkata', COALESCE(p.INSPECTED_AT, p.LATEST_REMARK_AT))::DATE AS DECD,
       CONVERT_TIMEZONE('Asia/Kolkata', p.PP_SENT_AT)::DATE AS SENT,
       NULLIF(TRIM(COALESCE(p.REJECTION_REMARKS, p.INSPECTION_COMMENTS)), '') AS REJ,
       UPPER(TRIM(p.ZCURRENT_PROCESS)) AS PROC,
       CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS TD,
       TO_VARCHAR(CONVERT_TIMEZONE('Asia/Kolkata', p.LOADED_AT), 'YYYY-MM-DD HH24:MI') AS LOADED
FROM {SRC} p LEFT JOIN cz ON cz.C = UPPER(TRIM(p.VENDOR_CITY))"""
FILTERS = [("div", "DIV"), ("sub_div", "SUB_DIV"), ("po_type", "PO_TYPE"), ("zone", "CITY_ZONE")]
RECV_BUCKETS = [("0-3 DAYS", 0, 3), ("4-7 DAYS", 4, 7), ("8-15 DAYS", 8, 15), ("16-30 DAYS", 16, 30), ("> 30 DAYS", 31, 10 ** 6)]
GRC_BUCKETS = [("PAST GRC", -10 ** 6, -1), ("0-7 DAYS", 0, 7), ("8-15 DAYS", 8, 15), ("16-30 DAYS", 16, 30), ("> 30 DAYS", 31, 10 ** 6),
               ("NO GRC DATE", None, None)]


def _load():
    with _LOCK:
        if _CACHE["val"] is not None and time.time() - _CACHE["at"] < TTL:
            return _CACHE["val"]
        names, raw = _read(ROWS_SQL)
        rows = [dict(zip(names, r)) for r in raw]
        td = max((r["TD"] for r in rows if r["TD"]), default=None) or datetime.date.today()
        loaded = max((r["LOADED"] for r in rows if r["LOADED"]), default="")
        val = {"rows": rows, "td": td, "loaded": loaded}
        _CACHE.update(at=time.time(), val=val)
        return val


def _days(a, b):
    return (b - a).days if a and b else None


def _avg(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 1) if xs else None


def _pos(rs):
    return len({r["PO"] for r in rs})


def _dashboard(data, flt):
    td = data["td"]
    mtd = td.replace(day=1)
    keep = lambda r: all(not v or r.get(c) in v for c, v in flt.items())   # noqa: E731
    rows = [r for r in data["rows"] if keep(r)]
    by = collections.defaultdict(list)
    for r in rows:
        by[r["ST"]].append(r)
    N, R, A, J, H = by["N"], by["R"], by["A"], by["J"], by["H"]
    D = [r for r in rows if r["DR"]]
    r_age = [_days(r["RECV"], td) for r in R]
    h_age = [_days(r["DECD"], td) for r in H]
    n_grc = [_days(td, r["GRC"]) for r in N]
    amtd = [r for r in A if r["APPR"] and r["APPR"] >= mtd]
    jmtd = [r for r in J if r["DECD"] and r["DECD"] >= mtd]
    past = [r for r in N if r["GRC"] and r["GRC"] < td]
    kpi = {
        "not_sent": {"p": _pos(N), "a": len(N), "q": sum(r["Q"] for r in N), "past_p": _pos(past), "past_a": len(past)},
        "received": {"p": _pos(R), "a": len(R), "age": _avg(r_age), "gt7": _pos([r for r, a in zip(R, r_age) if a is not None and a > 7])},
        "approved": {"p": _pos(A), "a": len(A), "mtd_p": _pos(amtd), "mtd_a": len(amtd),
                     "tat": _avg([_days(r["SENT"], r["APPR"]) for r in amtd])},
        "rejected": {"p": _pos(J), "a": len(J), "mtd_p": _pos(jmtd), "mtd_a": len(jmtd)},
        "hold": {"p": _pos(H), "a": len(H), "age": _avg(h_age)},
        "drafts": {"p": _pos(D), "a": len(D)},
    }

    def by_key(key, top=None):
        g = collections.OrderedDict()
        for st, rs in (("N", N), ("R", R), ("A", A), ("J", J), ("H", H)):
            for r in rs:
                k = r.get(key) or "NOT GIVEN"
                g.setdefault(k, {"k": k, "N": set(), "R": set(), "A": set(), "J": set(), "H": set()})[st].add(r["PO"])
        out = [dict({s: len(v[s]) for s in "NRAJH"}, k=v["k"]) for v in g.values()]
        out.sort(key=lambda x: -sum(x[s] for s in "NRAJH"))
        return out[:top] if top else out

    vend = {}
    for st, rs in (("N", N), ("R", R), ("H", H)):
        for r in rs:
            v = vend.setdefault(r["VC"], {"k": r["VC"], "name": r["VN"], "N": set(), "R": set(), "H": set(), "past": set(), "q": 0})
            v[st].add(r["PO"])
            v["q"] += r["Q"]
            if st == "N" and r["GRC"] and r["GRC"] < td:
                v["past"].add(r["PO"])
    vendors = sorted(({"k": v["k"], "name": v["name"], "N": len(v["N"]), "R": len(v["R"]), "H": len(v["H"]), "past": len(v["past"]),
                       "q": v["q"]} for v in vend.values()), key=lambda x: (-(x["N"] + x["R"] + x["H"]), -x["q"]))[:10]
    reasons = collections.Counter((r["REJ"] or "NOT GIVEN").strip().upper()[:60] for r in J)
    recv_b = [{"k": lab, "n": _pos([r for r, a in zip(R, r_age) if a is not None and lo <= a <= hi])} for lab, lo, hi in RECV_BUCKETS]
    # 18-Dec-2026 (user: "add same type section pp resolved but not approved"; meaning picked: received / inspected, not approved):
    # RECEIVED BY V2 (drafts included) + ON HOLD, by days since received - each bar opens its POs in the detailed report
    RH = R + H
    rh_age = [_days(r["RECV"], td) for r in RH]
    res_b = [{"k": lab, "n": _pos([r for r, a in zip(RH, rh_age) if a is not None and lo <= a <= hi])} for lab, lo, hi in RECV_BUCKETS]
    # 18-Dec-2026 (user: "approved but not dispatched to vender"): APPROVED whose T&A stage is still before "PP SENT BY V2 TO FOB
    # VEND" (mis_pp_explorers.PRE_DISPATCH), by days since approved - each bar opens its POs (detailed report tab pp-not-disp)
    ND = [r for r in A if r.get("PROC") in PRE_DISPATCH]
    nd_age = [_days(r["APPR"], td) for r in ND]
    nd_b = [{"k": lab, "n": _pos([r for r, a in zip(ND, nd_age) if a is not None and lo <= a <= hi])} for lab, lo, hi in RECV_BUCKETS]
    grc_b = []
    for lab, lo, hi in GRC_BUCKETS:
        rs = [r for r, a in zip(N, n_grc) if (a is None if lo is None else (a is not None and lo <= a <= hi))]
        grc_b.append({"k": lab, "n": _pos(rs), "a": len(rs)})
    days = [td - datetime.timedelta(days=i) for i in range(29, -1, -1)]

    def daily(rs, col):
        c = collections.defaultdict(set)
        for r in rs:
            if r[col]:
                c[r[col]].add(r["PO"])
        return [len(c.get(d, ())) for d in days]

    trend = {"labels": [d.isoformat() for d in days], "received": daily([r for r in rows if r["ST"] in "RAJH"], "RECV"),
             "approved": daily(A, "APPR"), "rejected": daily(J, "DECD")}
    opts = {k: sorted({r.get(c) for r in data["rows"] if r.get(c)}) for k, c in FILTERS}
    return {"as_of": td.isoformat(), "loaded": data["loaded"], "kpi": kpi, "by_div": by_key("DIV"), "vendors": vendors,
            "reasons": [{"k": k, "n": n} for k, n in reasons.most_common(8)], "recv_age": recv_b, "res_age": res_b, "nd_age": nd_b, "grc": grc_b, "trend": trend,
            "options": opts}


@router.get("")
def dashboard(div: str = "", sub_div: str = "", po_type: str = "", zone: str = "", refresh: int = 0,
              ctx: Ctx = Depends(require("mis.view"))):
    if refresh:
        _CACHE["at"] = 0.0
    args = {"div": div, "sub_div": sub_div, "po_type": po_type, "zone": zone}
    flt = {c: {x for x in args[k].split("|") if x} for k, c in FILTERS if args[k]}
    return _dashboard(_load(), flt)
