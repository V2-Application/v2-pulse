"""Retail Ops Dashboard card reports (17-Dec-2026): the dashboard cards that had no report of their own get one, at head-office level
(TERRITORY / ZONE / CLUSTER WISE roll-ups) and store level (STORE WISE, one row per active store), in the Retail Ops report design
(sopchk.Pack + /sop-checklist/app.js: a tab per sheet, TOTAL row, column filters, export, the Territory / Zone / Cluster / Store filter).

The figures are the dashboard's own: every report is worked out here from the dashboard's in-memory bundle (rodash._bundle_all(), the
same per-store datasets the cards read, rebuilt every 10 minutes), active stores only, placed by the MRST one liner's zone / cluster.
No Snowflake object of its own. V01 TO 0001 also reads the Productivity report's store sheet (sopchk.PRODX, its own cache).

Page /ro-card/<card>, data /api/v1/ro-card/<card>. Library: Retail Operations > RETAIL OPS DASHBOARD > CARD REPORTS > <card> (ro_layout.py LAYOUT), one link per sheet.
A card: per_store(bundle, stores) -> {store: {field: number}}, plus measure columns, each a summed field ("f") or a formula over the
other columns of its row ("calc", sopchk._calc - so the TOTAL row and the filter's recomputed TOTAL work the same way)."""
import datetime
import time

from fastapi import APIRouter, HTTPException

from . import hierfilter, rodash, sopchk
from .sopchk import Pack

LEVELS = ("TERRITORY", "ZONE", "CLUSTER", "STORE")
_BG = "#FFF2CC"
_GROW = [["gt", 0, "good"], ["lt", 0, "bad"]]


def _num(v):
    try:
        x = float(v)
        return x if x == x else 0.0
    except (TypeError, ValueError):
        return 0.0


def _up(v):
    return " ".join(str(v or "").split()).upper()


def _ist_month():
    return (datetime.datetime.utcnow() + datetime.timedelta(minutes=330)).strftime("%Y-%m")


def _rows(B, k):
    return (B.get(k) or {}).get("stores") or []


def _err(B, *ks):
    return next(((B.get(k) or {}).get("error") for k in ks if (B.get(k) or {}).get("error")), None)


def _date(B, k):
    return str((B.get(k) or {}).get("date") or "")


def _add(out, code, f):
    o = out.setdefault(code, {})
    for k, v in f.items():
        o[k] = o.get(k, 0.0) + _num(v)


# ---- the cards: per_store(B, st) -> {store: {field: value}}
def _cart(B, st):
    out = {}
    for s in _rows(B, "cart"):
        _add(out, _up(s.get("PLANT")), {k: s.get(k) for k in ("TD_Q", "TD_V", "LW_Q", "MTD_Q", "MTD_V", "LMTD_Q")})
    for s in _rows(B, "cartly"):
        _add(out, _up(s.get("PLANT")), {"LY_TD_Q": s.get("LY_TD_Q"), "LY_MTD_Q": s.get("LY_MTD_Q")})
    return out


def _stock(sloc):
    def f(B, st):
        out = {}
        for s in _rows(B, "stock"):
            if str(s.get("SLOC") or "").strip() == sloc:
                _add(out, _up(s.get("STORE_CODE")), {"Q": s.get("TD_Q"), "V": s.get("TD_V"), "MQ": s.get("MS_Q"), "MV": s.get("MS_V")})
        if sloc == "0017":   # the 0017 card also shows the C-article transfer 0017 -> 0006
            for s in _rows(B, "trf0617"):
                _add(out, _up(s.get("PLANT")), {"TQ": s.get("TD_Q"), "TV": s.get("TD_V"), "MTQ": s.get("MTD_Q"), "MTV": s.get("MTD_V")})
        return out
    return f


def _v01(B, st):
    out = {}
    for s in _rows(B, "v01"):
        _add(out, _up(s.get("ST_CD")), {"Q1": s.get("Q1"), "HU1": s.get("HU1"), "V1": s.get("V1"), "Q": s.get("Q")})
    return out


def _prd(B, st):
    out = {}
    for s in _rows(B, "prd0005"):
        _add(out, _up(s.get("STORE_CODE")), {k: s.get(k) for k in ("TD_PACK_HU", "TD_DISP_HU", "TD_PACK_Q", "TD_DISP_Q", "MTD_PACK_HU", "MTD_DISP_HU",
                                                                    "MTD_PACK_Q", "MTD_DISP_Q", "INPROC_HU", "INPROC_Q")})
    return out


def _v02(B, st):
    out = {}
    for s in _rows(B, "v02"):
        _add(out, _up(s.get("ST_CD")), {"Q": s.get("Q"), "V": s.get("V"), "N": 1})
    return out


_PRODX_V01 = "0002 DAILY MANPOWER - V01 TO 0001 STK TRANSFER / "


def _v01prod(B, st, ctx=None):
    out = {}
    for s in _rows(B, "v01"):
        _add(out, _up(s.get("ST_CD")), {"Q": s.get("Q")})
    px = getattr(sopchk, "PRODX", None)
    if px is None or ctx is None:
        return out
    s = px.sheet("MAIN")
    cols = s["columns"]
    path = {" / ".join([str(x) for x in (c.get("groups") or [])] + [str(c["name"])]): i for i, c in enumerate(cols)}
    want = {}
    for per in ("TD", "MTD"):
        want[per + "_MP"] = _PRODX_V01 + "MANPOWER PLAN / %s / PLAN" % per
        want[per + "_MA"] = _PRODX_V01 + "MANPOWER PLAN / %s / ACT" % per
        want[per + "_TP"] = _PRODX_V01 + "QTY TGT / %s / PLAN" % per
        want[per + "_TA"] = _PRODX_V01 + "QTY TGT / %s / ACT" % per
    ix = {k: path.get(v) for k, v in want.items()}
    sc = next((i for i, c in enumerate(cols) if _up(c["name"]) in ("ST CD", "ST_CD", "STORE CODE")), None)
    if sc is None:
        return out
    for r in px._data(s, "MAIN", ctx):
        code = _up(r[sc])
        if not code or sopchk._is_total(r):
            continue
        _add(out, code, {k: (r[i] if i is not None else 0) for k, i in ix.items()})
    return out


def _grts(B, st):
    out = {}
    for s in _rows(B, "grts"):
        code = _up(s.get("STORE_CODE"))
        if (st.get(code) or {}).get("territory") != "T2":   # season S, territory 2 stores only (as the card)
            continue
        bm, dim = _num(s.get("BGT")), _num(s.get("DIM")) or 30.0
        _add(out, code, {"BM": bm, "BT": bm / dim, "AT": s.get("TD"), "AM": s.get("MTD"), "Q1": s.get("Q0001"), "Q6": s.get("Q0006"), "Q17": s.get("Q0017")})
    return out


def _score(B, st):
    out = {}
    for s in _rows(B, "score"):
        _add(out, _up(s.get("ST")), {"R": 1 if _num(s.get("N_M")) > 0 else 0, "RL": 1 if _num(s.get("N_L")) > 0 else 0,
                                      "SCN": s.get("SCN_M"), "AS": s.get("ACT_SUM_M"), "N": s.get("N_M"), "DONE": s.get("DONE_M"), "PEND": s.get("PEND_M")})
    for code in st:   # every active store is in the budget, also those with nothing filled
        out.setdefault(code, {})["B"] = 1
    return out


def _mgrsc(B, st):
    """CM / ZM scorecards (Karma 'SCORECARD FOR CM / ZM'), this month (IST) and last month. A scorecard is placed by its store, else its
    area (cluster / zone code, also without the territory), else its manager as the store master's CM / zonal head (as the card);
    keys: a store code, "C:<cluster>", "Z:<zone>" or "X:" (not placed: TOTAL only). Each manager counts once (CMS / ZMS)."""
    zn, cn = _heads(B)
    cls, zns = {}, {}
    for a in st.values():
        cls.setdefault(a["cluster"], a)
        zns.setdefault(a["zone"], a)

    def by_code(idx, v):
        v = _up(v)
        if not v:
            return None
        if v in idx:
            return v
        hit = [k for k in idx if k.endswith("-" + v)]
        return hit[0] if len(hit) == 1 else None

    def by_head(heads, idx, nm):
        nm = _up(nm)
        hit = [k for k, h in heads.items() if nm and h == nm and k in idx]
        return hit[0] if len(hit) == 1 else None
    cur, out, seen = _ist_month(), {}, set()
    for s in _rows(B, "mgrsc"):
        role = _up(s.get("ROLE"))
        if role == "RM":
            continue
        code = _up(s.get("ST"))
        if code in st:
            key = code
        elif role == "ZM":
            z = by_code(zns, s.get("AREA")) or by_head(zn, zns, s.get("EMP_NAME"))
            key = "Z:" + z if z else "X:"
        else:
            c = by_code(cls, s.get("AREA")) or by_head(cn, cls, s.get("EMP_NAME"))
            key = "C:" + c if c else "X:"
        if str(s.get("MON") or "")[:7] != cur:
            _add(out, key, {"LN": s.get("N")})
            continue
        f = {"N": s.get("N"), "DONE": s.get("DONE"), "PEND": s.get("PEND")}
        if s.get("BGT") not in (None, ""):
            f.update(BS=s.get("BGT"), BN=1)
        a = s.get("ACT_REV") if s.get("ACT_REV") not in (None, "") else s.get("ACT")
        if a not in (None, ""):
            f.update(AS=a, AN=1)
        who = (role, _up(s.get("EMP_NAME")) or str(s.get("EMP_ID") or "") or code)
        if who not in seen:
            seen.add(who)
            f["CMS" if role == "CM" else "ZMS"] = 1
        _add(out, key, f)
    return out


_SD_TD = ("UNIF_BGT", "DRESS_AVL", "PRES", "IN_UNIF", "WO_UNIF", "MG_UNIF_BGT", "MG_UNIF_ACT", "MG_IN_UNIF")
_SD_MTD = ("PRES", "IN_UNIF", "WO_UNIF", "MG_IN_UNIF")


def _sdress(B, st):
    """STAFF DRESS (21-Dec-2026): retail app checklist DAILY ATTENDANCE SUMMURY dress answers per store (rodash "sdress"). Every active
    store is in the budget (B = 1 store, SDB = store-days to the TD date), also those that filled nothing."""
    out, days = {}, 0
    for s in _rows(B, "sdress"):
        days = max(days, int(_num(s.get("DAYS"))))
        f = {"F": s.get("TD_F"), "MF": s.get("MTD_F")}
        f.update({"T_" + k: s.get("TD_" + k) for k in _SD_TD})
        f.update({"M_" + k: s.get("MTD_" + k) for k in _SD_MTD})
        _add(out, _up(s.get("ST_CD")), f)
    for code in st:
        _add(out, code, {"B": 1, "SDB": days})
    return out


def _sdress_text(B):
    return {_up(s.get("ST_CD")): {"L_FE": s.get("E") or "", "L_FN": s.get("EN") or "", "L_FD": s.get("ED") or ""} for s in _rows(B, "sdress")}


_CMV_F = ("V", "D1", "D2", "P", "M1", "X1", "M2", "X2")


def _cmv(B, st):
    """CM VISIT STORE (24-Dec-2026): Karma CM VISIT CHECKLIST DAY 1 / DAY 2 per store (rodash "cmv"), TD and MTD. Every active store is in
    the budget (B = 1). TCL / MCL = 1 on the first visited store of each cluster (clusters visited; __C1 = clusters in scope)."""
    out, seen = {}, {"TD_": set(), "MTD_": set()}
    for s in sorted(_rows(B, "cmv"), key=lambda r: _natkey(r.get("ST_CD"))):
        code = _up(s.get("ST_CD"))
        f = {p[0] + "_" + k: s.get(p + k) for p in ("TD_", "MTD_") for k in _CMV_F}
        cl = (st.get(code) or {}).get("cluster")
        for p in ("TD_", "MTD_"):
            if cl and _num(s.get(p + "V")) > 0 and cl not in seen[p]:
                seen[p].add(cl)
                f[p[0] + "_CL"] = 1
        _add(out, code, f)
    for code in st:
        _add(out, code, {"B": 1})
    return out


def _cmv_text(B):
    return {_up(s.get("ST_CD")): {"L_LD": str(s.get("LD") or "")[:10], "L_LE": s.get("LE") or "", "L_LN": s.get("LN") or ""} for s in _rows(B, "cmv")}


def _cmv_cols():
    cols = [_m("B", "ACTIVE STORES", f="B", omit=True)] + [_m(p + x, p + x, f=p + "_" + x, omit=True) for p in ("T", "M") for x in ("M1", "X1", "M2", "X2")]
    for p, g in (("T", "TD"), ("M", "MTD")):
        cols += [_m(p + "V", "STORES VISITED", f=p + "_V", grp=g), _m(p + "VP", "VISIT %", "pct", calc=_r(p + "V", "B"), grp=g),
                 _m(p + "CLV", "CLUSTERS VISITED", f=p + "_CL", grp=g), _m(p + "CLN", "CLUSTERS NOT VISITED", calc="max(0, CLS - %sCLV)" % p, grp=g),
                 _m(p + "D1", "DAY 1 CHECKLISTS", f=p + "_D1", grp=g), _m(p + "D2", "DAY 2 CHECKLISTS", f=p + "_D2", grp=g),
                 _m(p + "P", "DAY 1 WITH DAY 2", f=p + "_P", grp=g), _m(p + "PP", "DAY 2 DONE %", "pct", calc=_r(p + "P", p + "D1"), grp=g),
                 _m(p + "S1", "DAY 1 SCORE %", "pct", calc=_r(p + "M1", p + "X1"), grp=g), _m(p + "S2", "DAY 2 SCORE %", "pct", calc=_r(p + "M2", p + "X2"), grp=g)]
    return [_m("CLS", "CLUSTERS", f="__C1")] + cols


def _m(a, name, fmt="num", f=None, calc=None, grp=None, rules=None, omit=False):
    c = {"col": a, "groups": [grp] if grp else [], "name": name, "fmt": fmt}
    if f:
        c["f"] = f
    if calc:
        c["calc"] = calc
    if rules:
        c["rules"] = rules
    if omit:
        c["omit"] = True
    if fmt == "num":
        c["dp"] = 0
    return c


def _g(a, b):   # growth: a / b - 1 (blank when there is no b)
    return "(%s / %s - 1) if %s else None" % (a, b, b)


def _r(a, b):   # ratio: a / b
    return "(%s / %s) if %s else None" % (a, b, b)


def _cart_cols():
    cols = []
    for per, c, y, cl, yl in (("TD", "LW_Q", "LY_TD_Q", "LWSD", "LYSD"), ("MTD", "LMTD_Q", "LY_MTD_Q", "L-MTD", "LYSP")):
        p = per
        cols += [_m(p + "Q", "SALE QTY", f=per + "_Q", grp=per), _m(p + "C", cl + " QTY", f=c, grp=per),
                 _m(p + "GC", "G/DG % VS " + cl, "pct", calc=_g(p + "Q", p + "C"), grp=per, rules=_GROW),
                 _m(p + "Y", yl + " QTY", f=y, grp=per), _m(p + "GY", "G/DG % VS " + yl, "pct", calc=_g(p + "Q", p + "Y"), grp=per, rules=_GROW),
                 _m(p + "V", "SALE VALUE", f=per + "_V", grp=per)]
    return cols


def _stock_cols(sloc):
    cols = [_m("Q", sloc + " QTY", f="Q", grp="TD STOCK"), _m("V", sloc + " VALUE", f="V", grp="TD STOCK"),
            _m("MQ", "QTY", f="MQ", grp="1ST OF MONTH"), _m("MV", "VALUE", f="MV", grp="1ST OF MONTH"),
            _m("CQ", "QTY CHANGE (MTD)", calc="Q - MQ", grp="1ST OF MONTH", rules=_GROW)]
    if sloc == "0017":
        cols += [_m("TQ", "TD QTY", f="TQ", grp="TRF 0017 → 0006"), _m("TV", "TD VALUE", f="TV", grp="TRF 0017 → 0006"),
                 _m("MTQ", "MTD QTY", f="MTQ", grp="TRF 0017 → 0006"), _m("MTV", "MTD VALUE", f="MTV", grp="TRF 0017 → 0006")]
    return cols


def _prd_cols():
    cols = []
    for p in ("TD", "MTD"):
        cols += [_m(p + "M", "MADE HU (BGT)", f=p + "_PACK_HU", grp=p), _m(p + "D", "DISP HU (ACT)", f=p + "_DISP_HU", grp=p),
                 _m(p + "P", "PEND HU", calc="max(0, %sM - %sD)" % (p, p), grp=p), _m(p + "A", "ACH %", "pct", calc=_r(p + "D", p + "M"), grp=p),
                 _m(p + "MQ", "MADE QTY", f=p + "_PACK_Q", grp=p), _m(p + "DQ", "DISP QTY", f=p + "_DISP_Q", grp=p),
                 _m(p + "PQ", "PEND QTY", calc="max(0, %sMQ - %sDQ)" % (p, p), grp=p), _m(p + "AQ", "QTY ACH %", "pct", calc=_r(p + "DQ", p + "MQ"), grp=p)]
    return cols + [_m("IPH", "IN PROCESS HU", f="INPROC_HU", grp="NOW"), _m("IPQ", "IN PROCESS QTY", f="INPROC_Q", grp="NOW")]


def _v01prod_cols():
    cols = [_m("VQ", "V01 PENDING NOW", f="Q", grp="V01")]
    for p in ("TD", "MTD"):
        cols += [_m(p + "T", "TRANSFERRED", f=p + "_TA", grp=p), _m(p + "G", "TARGET (V01 + RECEIVED)", calc="VQ + %sT" % p, grp=p),
                 _m(p + "A", "ACH %", "pct", calc=_r(p + "T", p + "G"), grp=p), _m(p + "P", "PRODX PLAN TGT", f=p + "_TP", grp=p),
                 _m(p + "MP", "MANPOWER PLAN", f=p + "_MP", grp=p), _m(p + "MA", "MANPOWER ACT", f=p + "_MA", grp=p)]
    return cols


CARDS = {
    "cart": {"title": "TOTAL SALE · C-ART", "per_store": _cart, "src": ("cart", "cartly"), "day": ("cart", "TD_DATE"), "cols": _cart_cols(),
             "note": "C-article sale quantity and value from the C-ARTICLE REPORT (PULSE.V_CO_C_ARTICLE_BI). TD vs LWSD (last week's same day) and "
                     "LYSD (same date last year); MTD vs L-MTD (last month's same days) and LYSP (same days last year, PULSE.V_RODASH_CART_LY). "
                     "G/DG % = sale qty / that qty - 1."},
    "stock0017": {"title": "0017 STOCK", "per_store": _stock("0017"), "src": ("stock", "trf0617"), "cols": _stock_cols("0017"),
                  "note": "0017 stock from the MIS stock report (PULSE.INV_MRST_MIS_DAY): TD = the latest day, 1st of month = the first day of the month "
                          "in the history. Transfer 0017 → 0006 = C-article qty moved back to 0006 (C-ARTICLE REPORT), value at MRP. Last year's stock "
                          "is not kept (history starts 29-Oct-2026)."},
    "stock0006": {"title": "0006 STOCK", "per_store": _stock("0006"), "src": ("stock",), "cols": _stock_cols("0006"),
                  "note": "0006 stock from the MIS stock report (PULSE.INV_MRST_MIS_DAY): TD = the latest day, 1st of month = the first day of the month "
                          "in the history. Last year's stock is not kept (history starts 29-Oct-2026)."},
    "v01": {"title": "V01 > 1 DAY'S", "per_store": _v01, "src": ("v01",),
            "cols": [_m("Q1", "QTY", f="Q1", grp="V01 > 1 DAY"), _m("HU1", "HU", f="HU1", grp="V01 > 1 DAY"), _m("V1", "VALUE", f="V1", grp="V01 > 1 DAY"),
                     _m("Q", "V01 TOTAL QTY", f="Q", grp="V01 NOW")],
            "note": "Store V01 pending stock older than 1 day (V01 pending report, PULSE.V_RODASH_V01_SSN)."},
    "prd0005": {"title": "0005 HU MADE VS DISPATCHED", "per_store": _prd, "src": ("prd0005",), "cols": _prd_cols(),
                "note": "Store 0005 (GRT) PRD report (PULSE.V_WM_STORE_PRD_0005_BI): BGT = HUs made (packed), ACT = HUs dispatched (gate exit), "
                        "TD = the latest dispatch day, MTD = this month to it. Ach % = dispatched / made. In process = HUs not yet dispatched now."},
    "v02": {"title": "V02 STOCK", "per_store": _v02, "src": ("v02",),
            "cols": [_m("N", "STORES WITH STOCK", f="N"), _m("Q", "STORE MSA QTY", f="Q"), _m("V", "STORE MSA VALUE", f="V")],
            "note": "Store MSA stock from SAP LX03 (warehouse SDC, each store's own MSA storage type, PULSE.V_RODASH_STORE_MSA). Value = qty x the "
                    "store's moving average price. DC stock is left out."},
    "v01prod": {"title": "V01 TO 0001 TRANSFER", "per_store": _v01prod, "src": ("v01",), "cols": _v01prod_cols(), "ctx": True,
                "note": "Target = V01 pending now (PULSE.V_RODASH_V01_SSN) + qty transferred V01 > 0001 in the period (Productivity report, "
                        "'0002 DAILY MANPOWER - V01 TO 0001 STK TRANSFER' ACT). Ach % = transferred / target. Plan target and manpower plan / ACT "
                        "are the Productivity report's own."},
    "grtbgt": {"title": "GRT BGT VS ACT", "per_store": _grts, "src": ("grts",), "t2": True,
               "cols": [_m("BM", "BGT (MONTH)", f="BM", grp="BGT"), _m("Q1", "0001", f="Q1", grp="BGT"), _m("Q6", "0006", f="Q6", grp="BGT"),
                        _m("Q17", "0017", f="Q17", grp="BGT"),
                        _m("BT", "BGT", f="BT", grp="TD"), _m("AT", "ACT", f="AT", grp="TD"), _m("PT", "ACH %", "pct", calc=_r("AT", "BT"), grp="TD"),
                        _m("AM", "ACT", f="AM", grp="MTD"), _m("PM", "ACH %", "pct", calc=_r("AM", "BM"), grp="MTD"),
                        _m("BAL", "BALANCE (BGT - MTD ACT)", calc="BM - AM", grp="MTD")],
               "note": "Season S, territory 2 stores only. BGT = season-S SAP MB52 stock in 0001 + 0006 + 0017 on the 1st of the month, frozen per "
                       "store (PULSE.RODASH_GRT_BGT_MB52); TD BGT = month BGT / days in the month. ACT = season-S qty dispatched from 0005 "
                       "(PULSE.V_WM_STORE_PRD_0005_BI). Balance = month BGT - MTD ACT."},
    "score": {"title": "SCORE CARD", "per_store": _score, "src": ("score",), "day": ("score", "D"),
              "cols": [_m("B", "BGT (STORES)", f="B", grp="STORE SCORECARD REVIEW"), _m("R", "ACT (REVIEWED)", f="R", grp="STORE SCORECARD REVIEW"),
                       _m("P", "PENDING", calc="max(0, B - R)", grp="STORE SCORECARD REVIEW"),
                       _m("A", "ACH %", "pct", calc=_r("R", "B"), grp="STORE SCORECARD REVIEW"),
                       _m("SC", "SCORE (OF 100)", "num", calc="(AS / SCN) if SCN else None", grp="STORE SCORECARD REVIEW"),
                       _m("RL", "REVIEWED LAST MONTH", f="RL", grp="STORE SCORECARD REVIEW"),
                       _m("SCN", "SCORED REVIEWS", f="SCN", omit=True), _m("AS", "SCORE SUM", f="AS", omit=True)],
              "note": "Retail app checklist 'STORE SCORECARD REVIEW' (PULSE.V_RODASH_SCORECARD), this month (IST). BGT = active stores; ACT = stores "
                      "reviewed this month; Ach % = ACT / BGT. Score = ACT score after CM review, out of 100."},
    "mgrsc": {"title": "CM - ZM SCORECARD STATUS", "per_store": _mgrsc, "src": ("mgrsc",), "day": ("mgrsc", "L"),
              "cols": [_m("C1", "CLUSTERS (CM BGT)", f="__C1", grp="CM"), _m("CMS", "CM SUBMITTED", f="CMS", grp="CM"),
                       _m("Z1", "ZONES (ZM BGT)", f="__Z1", grp="ZM"), _m("ZMS", "ZM SUBMITTED", f="ZMS", grp="ZM"),
                       _m("N", "SUBMISSIONS", f="N", grp="THIS MONTH"), _m("DONE", "REVIEW DONE", f="DONE", grp="THIS MONTH"),
                       _m("PEND", "REVIEW PENDING", f="PEND", grp="THIS MONTH"), _m("A", "DONE %", "pct", calc=_r("DONE", "N"), grp="THIS MONTH"),
                       _m("BA", "MEAN BGT SCORE", calc="(BS / BN) if BN else None", grp="THIS MONTH"),
                       _m("AA", "MEAN ACT SCORE", calc="(AS / AN) if AN else None", grp="THIS MONTH"),
                       _m("LN", "SUBMISSIONS", f="LN", grp="LAST MONTH"),
                       _m("BS", "BS", f="BS", omit=True), _m("BN", "BN", f="BN", omit=True), _m("AS", "AS", f="AS", omit=True), _m("AN", "AN", f="AN", omit=True)],
              "note": "Karma checklists SCORECARD FOR CM / ZM (PULSE.V_RODASH_MGR_SCORECARD), this month (IST), last month alongside. A scorecard is "
                      "placed by its store, else its cluster / zone, else its manager as the store master's CM / zonal head; one not placed counts "
                      "in TOTAL only. BGT = clusters (CM) and zones (ZM) in scope. Store wise = scorecards filed with a store code."},
    "sdress": {"title": "STAFF DRESS", "per_store": _sdress, "src": ("sdress",), "text": _sdress_text, "folder": "/HO/MASTERS/STAFF DRESS",
               "text_cols": [("L_FE", "FILLED BY E-CODE"), ("L_FN", "FILLED BY NAME"), ("L_FD", "FILLED BY DESIG")],
               "cols": [_m("B", "STORES (BGT)", f="B", grp="TD"), _m("F", "STORES FILLED", f="F", grp="TD"),
                        _m("FP", "FILLED %", "pct", calc=_r("F", "B"), grp="TD"),
                        _m("UB", "UNIFORM BGT (2 PER STAFF)", f="T_UNIF_BGT", grp="TD"), _m("DA", "DRESS AVAILABLE", f="T_DRESS_AVL", grp="TD"),
                        _m("DG", "DRESS GAP (BGT - AVL)", calc="UB - DA", grp="TD"), _m("DP", "DRESS AVL %", "pct", calc=_r("DA", "UB"), grp="TD"),
                        _m("PR", "PRESENT STAFF", f="T_PRES", grp="TD"), _m("IU", "IN UNIFORM", f="T_IN_UNIF", grp="TD"),
                        _m("WU", "WITHOUT UNIFORM", f="T_WO_UNIF", grp="TD"), _m("UP", "IN UNIFORM %", "pct", calc=_r("IU", "PR"), grp="TD"),
                        _m("MB", "MGMT UNIFORM BGT", f="T_MG_UNIF_BGT", grp="TD"), _m("MA", "MGMT UNIFORM ACT", f="T_MG_UNIF_ACT", grp="TD"),
                        _m("MI", "MGMT IN UNIFORM", f="T_MG_IN_UNIF", grp="TD"),
                        _m("SDB", "STORE-DAYS (BGT)", f="SDB", grp="MTD"), _m("MF", "STORE-DAYS FILLED", f="MF", grp="MTD"),
                        _m("MFP", "FILLED %", "pct", calc=_r("MF", "SDB"), grp="MTD"),
                        _m("MP", "PRESENT STAFF-DAYS", f="M_PRES", grp="MTD"), _m("MIU", "IN UNIFORM STAFF-DAYS", f="M_IN_UNIF", grp="MTD"),
                        _m("MWU", "WITHOUT UNIFORM STAFF-DAYS", f="M_WO_UNIF", grp="MTD"),
                        _m("MUP", "IN UNIFORM %", "pct", calc=_r("MIU", "MP"), grp="MTD"),
                        _m("MMI", "MGMT IN UNIFORM STAFF-DAYS", f="M_MG_IN_UNIF", grp="MTD")],
               "note": "Retail app Karma checklist DAILY ATTENDANCE SUMMURY, filled by each store every day (staff dress questions from "
                       "23-Nov-2026), PULSE.V_STAFF_DRESS_DAY. TD = the latest day at least 100 stores filled; MTD = the 1st of the month to TD. "
                       "Uniform BGT = 2 per staff as per hierarchy; dress available = the store's count; in uniform % = staff in uniform / present "
                       "staff. MTD sums staff-days. BGT = active stores (store-days = stores x days to TD). Store wise: who filled the TD checklist."},
    "cmv": {"title": "CM VISIT STORE", "per_store": _cmv, "src": ("cmv",), "text": _cmv_text, "folder": "/HO/CM VISIT",
            "text_cols": [("L_LD", "LAST VISIT (MTD)"), ("L_LE", "LAST VISIT BY E-CODE"), ("L_LN", "LAST VISIT BY NAME")],
            "cols": _cmv_cols(),
            "note": "Retail app Karma checklists CM VISIT CHECKLIST DAY 1 / DAY 2, filled by the cluster manager at the store visited (DAY 1, then "
                    "DAY 2 there the next day), PULSE.V_CM_VISIT; Karma copy daily, so TD = its latest day, MTD = the 1st of the month to TD. "
                    "Stores visited = active stores with a DAY 1 or DAY 2 checklist (the store code typed in the checklist); clusters visited = "
                    "clusters with a store visited (CLUSTERS = clusters in scope; the cluster sheet's CM NAME is the store master's). DAY 2 DONE % = "
                    "DAY 1 visits with their DAY 2 (same store, same e-code, within 2 days). Score % = marks given / max marks (DAY 1 out of 131, "
                    "DAY 2 out of 175). Store wise: the store's last visit this month and who made it."},
}
for _c in ("BA", "AA"):
    next(x for x in CARDS["mgrsc"]["cols"] if x["col"] == _c)["dp"] = 1
CARDS["score"]["cols"][4]["dp"] = 1


def _heads(B):
    zn, cn = {}, {}
    for r in _rows(B, "names"):
        z, c = _up(r.get("Z")), _up(r.get("C"))
        if z and r.get("ZN"):
            zn.setdefault(z, _up(r.get("ZN")))
        if c and r.get("CN"):
            cn.setdefault(c, _up(r.get("CN")))
    return zn, cn


def _labels(L):
    t = {"col": "L_T", "groups": [], "name": "TERRITORY", "fmt": "text", "bg": _BG}
    z = {"col": "L_Z", "groups": [], "name": "ZONE", "fmt": "text", "bg": _BG}
    zm = {"col": "L_ZM", "groups": [], "name": "ZM NAME", "fmt": "text", "bg": _BG}
    c = {"col": "L_C", "groups": [], "name": "CLUSTER", "fmt": "text", "bg": _BG}
    cm = {"col": "L_CM", "groups": [], "name": "CM NAME", "fmt": "text", "bg": _BG}
    if L == "TERRITORY":
        return [t]
    if L == "ZONE":
        return [t, z, zm]
    if L == "CLUSTER":
        return [t, z, zm, c, cm]
    return [t, z, c, {"col": "ST_CD", "groups": [], "name": "ST CD", "fmt": "text", "bg": _BG},
            {"col": "L_NM", "groups": [], "name": "ST NM", "fmt": "text", "bg": _BG}, {"col": "L_ST", "groups": [], "name": "STATE", "fmt": "text", "bg": _BG}]


def _spec(code, card):
    sheets = []
    for L in LEVELS:
        txt = [{"col": c, "groups": [], "name": n, "fmt": "text", "bg": _BG} for c, n in card.get("text_cols") or []] if L == "STORE" else []
        cols = _labels(L) + txt + ([] if L == "STORE" else [_m("NST", "STORES", f="__N", grp=None)]) + [dict(c) for c in card["cols"]]
        sheets.append({"key": L, "sheet": "%s WISE" % L, "kind": "one", "title": "%s · %s WISE" % (card["title"], L), "group": "",
                       "link_title": "%s — %s" % (card["title"], "Store wise" if L == "STORE" else L.title() + " wise (HO)"),
                       "depth": 1 + max(len(c.get("groups") or []) for c in cols), "store_col": "ST_CD" if L == "STORE" else None,
                       "rows": 500, "export": True, "nosub": L != "STORE", "columns": cols})
    return {"source": "Retail Ops Dashboard · " + card["title"], "loaded_at": "", "sheets": sheets}


def _natkey(v):
    import re
    return [(0, int(x)) if x.isdigit() else (1, x) for x in re.split(r"(\d+)", str(v or ""))]


class CardPack(Pack):
    """A dashboard card as a Retail Ops report: its sheets worked out from the dashboard's bundle (no Snowflake read of its own)."""

    def __init__(self, code, card):
        self.card = card
        super().__init__("rocard-" + code, "/api/v1/ro-card/" + code, "/ro-card/" + code, _spec(code, card),
                         {"": card.get("folder") or "/RETAIL OPS DASHBOARD/CARD REPORTS/" + card["title"]}, [], card["title"], new_folders=True)

    def _levels(self, s):
        return False   # every level a sheet of its own

    def _meta(self, uid, d=None):
        B = rodash._bundle_all() or {}
        if self.card.get("day"):   # a dataset without an L / D date column (C-ARTICLE: TD_DATE)
            k, f = self.card["day"]
            day = max((str(r.get(f) or "")[:10] for r in _rows(B, k)), default="")
        else:
            day = next((_date(B, k) for k in self.card["src"] if _date(B, k)), "")
        return {"title": "%s — %s" % (self.tag, day or "latest"), "td": day, "note": self.card["note"]}, str(B.get("built_at") or "")

    def _data(self, s, key, ctx, d=None):
        B = rodash._bundle_all() or {}
        e = _err(B, *self.card["src"])
        if e:
            raise HTTPException(503, "%s: %s" % (self.card["title"], e))
        st, _ = hierfilter._all_stores()
        mk = ("rocard", self.code, key, str(B.get("built_at")), None if ctx.scope.all else tuple(sorted(ctx.scope.sites or [])))
        hit = Pack._MEM.get(mk)
        if hit and time.time() - hit[0] < sopchk.CACHE_SECONDS:
            return hit[1]
        vals = self.card["per_store"](B, st, ctx) if self.card.get("ctx") else self.card["per_store"](B, st)
        mine = hierfilter.stores(ctx)
        if self.card.get("t2"):
            mine = {k: v for k, v in mine.items() if v["territory"] == "T2"}
        rows = self._rows(s, key, B, mine, vals)
        if len(Pack._MEM) > 60:
            Pack._MEM.clear()
        Pack._MEM[mk] = (time.time(), rows)
        return rows

    def _line(self, s, labels, agg):
        out = list(labels)
        vals = {}
        for c in s["columns"][len(labels):]:
            if c.get("calc"):
                v = sopchk._calc(c["calc"], {k: (x if x is not None else 0.0) for k, x in vals.items()})
            else:
                v = agg.get(c.get("f") or c["col"], 0.0)
            vals[c["col"]] = v
            out.append(v)
        return out

    def _rows(self, s, L, B, mine, vals):
        nlab = sum(1 for c in s["columns"] if c["col"].startswith("L_") or c["col"] == "ST_CD")
        zn, cn = _heads(B)
        txt = self.card["text"](B) if L == "STORE" and self.card.get("text") else {}
        groups, tot, c1, z1 = {}, {}, set(), set()

        def put(k, a, f):
            g = groups.setdefault(k, {"a": a, "f": {}})
            for x, v in f.items():
                g["f"][x] = g["f"].get(x, 0.0) + _num(v)
        for code in sorted(mine, key=_natkey):
            a = mine[code]
            f = dict(vals.get(code) or {})
            f["__N"] = 1
            if a["cluster"] not in c1:   # the first store of each cluster / zone carries its count (CM / ZM budget)
                c1.add(a["cluster"])
                f["__C1"] = 1
            if a["zone"] not in z1:
                z1.add(a["zone"])
                f["__Z1"] = 1
            put(self._key(L, a, code), a, f)
        clus = {a["cluster"]: a for a in mine.values()}
        zones = {a["zone"]: a for a in mine.values()}
        for k, f in vals.items():   # figures filed at a cluster / zone, not a store (CM / ZM scorecards): HO sheets only
            a = clus.get(k[2:]) if k.startswith("C:") else zones.get(k[2:]) if k.startswith("Z:") else None
            if a is None or L == "STORE" or (k.startswith("Z:") and L == "CLUSTER"):
                if k.startswith(("C:", "Z:", "X:")) and (a is not None or (k.startswith("X:") and len(mine) == len(hierfilter._all_stores()[0]))):
                    for x, v in f.items():   # a ZM scorecard has no cluster, an unplaced one no place: TOTAL only
                        tot[x] = tot.get(x, 0.0) + _num(v)
                continue
            put(self._key(L, a, None), a, f)
        for g in groups.values():
            for x, v in g["f"].items():
                tot[x] = tot.get(x, 0.0) + v
        body = []
        for k in sorted(groups, key=lambda t: [_natkey(x) for x in t]):
            a = groups[k]["a"]
            lab = {"TERRITORY": [a["territory"]], "ZONE": [a["territory"], a["zone"], zn.get(a["zone"], "")],
                   "CLUSTER": [a["territory"], a["zone"], zn.get(a["zone"], ""), a["cluster"], cn.get(a["cluster"], "")],
                   "STORE": [a["territory"], a["zone"], a["cluster"], k[-1], a["name"], a["state"]]}[L]
            if L == "STORE" and self.card.get("text_cols"):   # text columns of the store sheet (STAFF DRESS: who filled it)
                tx = txt.get(k[-1]) or {}
                lab += [tx.get(c, "") for c, _n in self.card["text_cols"]]
            body.append(self._line(s, lab, groups[k]["f"]))
        if not body:
            return []
        return [self._line(s, ["TOTAL"] + [None] * (nlab - 1), tot)] + body

    @staticmethod
    def _key(L, a, code):
        return {"TERRITORY": (a["territory"],), "ZONE": (a["territory"], a["zone"]), "CLUSTER": (a["territory"], a["zone"], a["cluster"]),
                "STORE": (a["territory"], a["zone"], a["cluster"], code)}[L]


PACKS = {code: CardPack(code, card) for code, card in CARDS.items() if code != "sdress"}
# 22-Dec-2026 (user): /ro-card/sdress is the retail app's STAFF DRESS DETAILS Excel (STAFF WISE DETAILS + STORE SUMMARY, modules/sdressx.py);
# CARDS["sdress"] stays the dashboard's in-uniform card (rodash "sdress") definition only
from . import sdressx  # noqa: E402
PACKS["sdress"] = sdressx.PACK
router = APIRouter()
for _p in PACKS.values():   # the routes themselves (include_router would nest one start-up layer per pack: RecursionError at start)
    router.routes.extend(_p.router.routes)


def page_html(code, template):
    """The card's page: the Retail Ops report page (/sop-checklist/app.js) on its own API."""
    p = PACKS.get(code)
    if not p:
        raise HTTPException(404, "No such report.")
    t = p.card["title"]
    return (template.replace("{{TITLE}}", t).replace("{{API}}", "/api/v1/ro-card/" + code)
            .replace("{{SUB}}", p.card.get("sub") or "Retail Ops Dashboard card report · HO (territory / zone / cluster) and store wise"))


def seed(cur):
    for p in PACKS.values():
        p.seed(cur)
