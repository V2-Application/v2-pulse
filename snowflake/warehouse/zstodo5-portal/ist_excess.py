"""Inter Store Transfer - "Excess (all stores)" tab on /ist (user 24-10-2026: see how much is excess across all stores,
store wise, for information only). Same rules as the daily IST list, but every store x major category is shown, not only
the ones that found a short store:
  stock  = SLoc 0001 + 0002, pipeline = in transit + RDC / hub pending + PTL (counted as the store's own stock)
  keep   = MBQ + 30-day sale (next 30 days plan; MBQ 0 category: MAX(plan, last 30 days actual))
  excess = MAX(MIN(stock + pipeline - MBQ - keep sale, stock), 0)     basis "sale" (what IST can send)
           MAX(MIN(stock + pipeline - MBQ, stock), 0)                 basis "nosale"
  MBQ 0 category with no sale in 30 days: not in IST; shown (whole stock) only when "dead" is ticked
Store excess = sum of its categories' excess (a short category doesn't offset an excess one).
Planned out = qty of the store x category in today's daily list (PULSE.IST_NEAREST_FIRST)."""
from __future__ import annotations

import datetime as dt
import io
import sys
import threading
import time

from openpyxl import Workbook

import data

SRC = "V2RETAIL.PULSE.IST_BGT_INPUT"
LIST = "V2RETAIL.PULSE.IST_NEAREST_FIRST"
SEGS = ("APP", "GM", "MKT")   # user 03-11-2026: excess only for these segments (NT consumables, FAB etc. left out)
SEG_SQL = "(" + ", ".join(f"'{x}'" for x in SEGS) + ")"
CHECK_EVERY = 600     # seconds between checks of the source tables' LAST_ALTERED
# filter key (query string, same names as the page filters) -> row field
FILTERS = {"from": "ST_CD", "maj_cat": "MAJ_CAT", "seg": "SEG", "div": "DIV", "from_zone": "ZONE", "from_region": "REGION"}
F = ["ST_CD", "ST_NM", "ZONE", "REGION", "SEG", "DIV", "SUB_DIV", "MAJ_CAT", "MBQ", "STOCK", "S0001", "S0002", "PIPE",
     "PLAN30", "SALE30", "UV", "OUT", "P_IT", "P_RDC", "P_HUB", "P_PTL", "BGT", "AUTO", "WPW", "MBQ_REAL"]   # PLAN30 = MAX(BGT, AUTO) (12-11-2026)
IX = {k: i for i, k in enumerate(F)}

_C = {"stamp": None, "checked": 0.0, "rows": None, "as_of": None}
_LOCK = threading.Lock()


def _stamp(cur):
    return cur.execute("SELECT LISTAGG(TABLE_NAME || '=' || LAST_ALTERED::VARCHAR, ',') WITHIN GROUP (ORDER BY TABLE_NAME) "
                       "FROM V2RETAIL.INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'PULSE' AND TABLE_NAME IN "
                       "('IST_BGT_INPUT', 'IST_NEAREST_FIRST')").fetchone()[0]


def _rows():
    """Store x major category rows with stock (cached; reloaded when the daily tables change)."""
    with _LOCK:
        if _C["rows"] is not None and time.time() - _C["checked"] < CHECK_EVERY:
            return _C["rows"]
        conn = data.connect()
        try:
            cur = conn.cursor()
            stamp = _stamp(cur)
            _C["checked"] = time.time()
            if _C["rows"] is not None and stamp == _C["stamp"]:
                return _C["rows"]
            out = {(s, c): float(q) for s, c, q in cur.execute(
                f"SELECT FROM_ST_CD, MAJ_CAT, SUM(UNITS) FROM {LIST} WHERE UNITS > 0 GROUP BY 1, 2").fetchall()}
            cur.execute(f"""SELECT ST_CD, ST_NM, ZONE_CODE, REGION_CODE, SEG, "DIV", SUB_DIV, MAJ_CAT, NVL(MBQ_BGT, 0),
                                   NVL(STOCK_Q_0001, 0), NVL(STOCK_Q_0002, 0), NVL(PIPE_Q, 0), NVL(PLAN_SALE_30D, 0),
                                   NVL(SALE_Q_L30D, 0), NVL(STOCK_V, 0), NVL(STOCK_Q, 0), AS_OF_DT,
                                   NVL(PIPE_INTRANSIT, 0), NVL(PIPE_RDC_PRD, 0), NVL(PIPE_HUB_PRD, 0), NVL(PIPE_PTL, 0),
                                   NVL(BGT_SALE_PLAN, 0), NVL(AUTO_SALE_PLAN, 0), IFF(PLAN_SEASON IN ('W', 'PW'), 1, 0)
                            FROM {SRC} WHERE (NVL(STOCK_Q_0001, 0) + NVL(STOCK_Q_0002, 0) > 0 OR NVL(PIPE_Q, 0) > 0)
                              AND UPPER(SEG) IN {SEG_SQL}""")
            rows, as_of, it = [], None, sys.intern
            for st, nm, z, rg, sg, dv, sd, c, mbq, s1, s2, pipe, plan, s30, sv, sq, as_of, pit, prdc, phub, pptl, bgt, auto, wpw in cur:
                s1, s2 = max(float(s1), 0.0), max(float(s2), 0.0)
                rows.append((it(st), it(nm or ""), it(z or ""), it(rg or ""), it(sg or ""), it(dv or ""), it(sd or ""),
                             it(c), 0.0 if wpw else float(mbq), s1 + s2, s1, s2, float(pipe), float(plan), float(s30),   # W/PW sender MBQ 0 (12-11-2026)
                             float(sv) / float(sq) if float(sq) > 0 else 0.0, out.get((st, c), 0.0),
                             float(pit), float(prdc), float(phub), float(pptl), float(bgt), float(auto), int(wpw), float(mbq)))
            _C.update(stamp=stamp, rows=rows, as_of=as_of)
            return rows
        finally:
            conn.close()


def _calc(r, basis, dead):
    """(keep sale, excess, flag) for one row, or None when the row is not shown."""
    mbq, stk, pipe, plan, s30 = r[IX["MBQ"]], r[IX["STOCK"]], r[IX["PIPE"]], r[IX["PLAN30"]], r[IX["SALE30"]]
    wpw = r[IX["WPW"]]
    if mbq <= 0 and s30 <= 0 and not wpw:   # MBQ 0 + no sale in 30 days: not part of IST (W / PW always take part)
        return (0.0, stk, "MBQ 0, NO SALE 30D", stk + r[IX["PIPE"]]) if dead else None
    keep = plan if (mbq > 0 or wpw) else max(plan, s30)
    tot = stk + pipe - mbq - (keep if basis == "sale" else 0.0)    # total incl. pipeline (user 12-11-2026)
    ex = min(tot, stk)                                               # in store, pickable
    return keep, max(ex, 0.0), "MBQ 0, SELLING" if (mbq <= 0 and not wpw) else "", max(tot, 0.0)


def _alc(r):   # ALC MBQ / allocation short of the store x category (display only, 12-11-2026)
    import ist
    return ist.alc_fields(r[0], r[7], r[IX["MBQ_REAL"]], r[IX["STOCK"]], r[IX["PIPE"]])


def _lev(m):   # sale plan leverage (user 12-11-2026)
    return 1.5 if m <= 100 else 1.3 if m <= 200 else 1.2


def _want(args):
    w = {}
    for k, col in FILTERS.items():
        v = (args.get(k) or "").strip()
        if v:
            w[IX[col]] = {(x.strip().split(" ")[0] if k == "from" else x.strip()).upper() for x in v.split(",") if x.strip()}   # "HO08 - name" -> HO08
    return w


def _detail_rows(args):
    basis = "nosale" if args.get("basis") == "nosale" else "sale"
    dead = args.get("dead") == "1"
    w = _want(args)
    for r in _rows():
        if any(str(r[i]).upper() not in s for i, s in w.items()):
            continue
        k = _calc(r, basis, dead)
        if k is None or k[3] < 0.5:   # total excess incl. pipeline (pickable can be 0 when it is all in the pipeline)
            continue
        keep, ex, flag, tot = k
        yield {"ST_CD": r[0], "ST_NM": r[1], "ZONE": r[2], "REGION": r[3], "SEG": r[4], "DIV": r[5], "SUB_DIV": r[6],
               "MAJ_CAT": r[7], "STOCK": r[IX["STOCK"]], "S0001": r[IX["S0001"]], "S0002": r[IX["S0002"]],
               "PIPE": r[IX["PIPE"]], "P_IT": r[IX["P_IT"]], "P_RDC": r[IX["P_RDC"]], "P_HUB": r[IX["P_HUB"]],
               "P_PTL": r[IX["P_PTL"]], "STK_PIPE": r[IX["STOCK"]] + r[IX["PIPE"]], "MBQ": r[IX["MBQ"]], "BGT_SALE": r[IX["BGT"]], "AUTO_SALE": r[IX["AUTO"]],
               "MAX_SALE": max(r[IX["BGT"]], r[IX["AUTO"]]), "SALE_LEV": _lev(max(r[IX["BGT"]], r[IX["AUTO"]])) if r[IX["WPW"]] else 1.0, "KEEP_SALE": keep, "SALE30": r[IX["SALE30"]],
               **_alc(r),
               "EXCESS_TOTAL": round(tot), "EXCESS_PIPE": round(tot) - round(ex), "EXCESS": round(ex), "EXCESS_VALUE": round(ex * r[IX["UV"]], 2), "OUT": r[IX["OUT"]],
               "LEFT": max(round(ex) - r[IX["OUT"]], 0), "FLAG": flag}


def _stores(rows):
    g = {}
    for d in rows:
        s = g.get(d["ST_CD"])
        if s is None:
            s = g[d["ST_CD"]] = {"ST_CD": d["ST_CD"], "ST_NM": d["ST_NM"], "ZONE": d["ZONE"], "REGION": d["REGION"],
                                 "CATS": 0, "STOCK": 0.0, "P_IT": 0.0, "P_RDC": 0.0, "P_HUB": 0.0,
                                 "P_PTL": 0.0, "PIPE": 0.0, "STK_PIPE": 0.0, "MBQ": 0.0, "EXCESS_TOTAL": 0, "EXCESS": 0, "EXCESS_VALUE": 0.0, "OUT": 0.0,
                                 "LEFT": 0.0, "MBQ0_CATS": 0}
        s["CATS"] += 1
        s["MBQ0_CATS"] += 1 if d["FLAG"] else 0
        for k in ("STOCK", "P_IT", "P_RDC", "P_HUB", "P_PTL", "PIPE", "STK_PIPE", "MBQ", "EXCESS_TOTAL", "EXCESS", "EXCESS_VALUE", "OUT", "LEFT"):
            s[k] += d[k]
    for s in g.values():
        s["EXCESS_VALUE"] = round(s["EXCESS_VALUE"], 2)
    return sorted(g.values(), key=lambda s: -s["EXCESS"])


def excess(args) -> dict:
    """Store-wise excess for the page filters; detail=<store> adds that store's categories.
    grid=<SZ | RNG_SEG | ...> = the same at grid value level (PULSE.IST_EXCESS_GRID, user 03-11-2026)."""
    if _grid(args):
        return grid_excess(args)
    rows = list(_detail_rows(args))
    stores = _stores(rows)
    det = args.get("detail")
    return {"stores": stores, "detail": sorted([d for d in rows if d["ST_CD"] == det], key=lambda d: -d["EXCESS"]) if det else None,
            "total": {"stores": len(stores), "cats": len(rows), "excess": sum(d["EXCESS"] for d in rows),
                      "excess_total": sum(d["EXCESS_TOTAL"] for d in rows),
                      "value": round(sum(d["EXCESS_VALUE"] for d in rows), 2), "out": sum(d["OUT"] for d in rows),
                      "left": sum(d["LEFT"] for d in rows)},
            "as_of": f"{_C['as_of']:%d-%m-%Y}" if _C["as_of"] else None}


S_COLS = [("STORE", "ST_CD"), ("STORE NAME", "ST_NM"), ("ZONE", "ZONE"), ("REGION", "REGION"),
          ("MAJ CATS IN EXCESS", "CATS"), ("OF WHICH MBQ 0", "MBQ0_CATS"), ("TTL STORE STOCK (0001+0002) OF THOSE CATS", "STOCK"),
          ("IN TRANSIT", "P_IT"), ("RDC PENDING", "P_RDC"), ("HUB PENDING", "P_HUB"), ("PTL", "P_PTL"), ("TTL PIPELINE", "PIPE"),
          ("TTL STORE STOCK + PIPELINE", "STK_PIPE"),
          ("MBQ OF THOSE CATS", "MBQ"), ("TOTAL STORE EXCESS INCL. PIPELINE", "EXCESS_TOTAL"), ("EXCESS IN STORE (PICKABLE)", "EXCESS"), ("EXCESS VALUE", "EXCESS_VALUE"),
          ("PLANNED OUT (IST LIST)", "OUT"), ("EXCESS LEFT", "LEFT")]
C_COLS = [("STORE", "ST_CD"), ("STORE NAME", "ST_NM"), ("ZONE", "ZONE"), ("REGION", "REGION"), ("SEG", "SEG"),
          ("DIV", "DIV"), ("SUB DIV", "SUB_DIV"), ("MAJ CAT", "MAJ_CAT"), ("SEASON", "SEASON"), ("0001", "S0001"), ("0002", "S0002"),
          ("TTL STORE STOCK (0001+0002)", "STOCK"), ("IN TRANSIT", "P_IT"), ("RDC PENDING", "P_RDC"), ("HUB PENDING", "P_HUB"),
          ("PTL", "P_PTL"), ("TTL PIPELINE", "PIPE"), ("TTL STORE STOCK + PIPELINE", "STK_PIPE"), ("MBQ", "MBQ"), ("BUDGET SALE PLAN", "BGT_SALE"),
          ("AUTO SALE PLAN", "AUTO_SALE"), ("MAX SALE PLAN", "MAX_SALE"), ("LEVERAGE", "SALE_LEV"),
          ("SALE PLAN KEPT = MAX x LEVERAGE (W TILL 31-MAR, PW TILL 28-FEB, ELSE 30D)", "KEEP_SALE"),
          ("ACTUAL SALE LAST 30D", "SALE30"), ("ALC DAYS", "ALC_DAYS"), ("SALE PER DAY", "SALE_PD"),
          ("ALC MBQ (MBQ + (ALC DAYS + 7) x SALE/DAY)", "ALC_MBQ"), ("ALLOCATION SHORT", "ALC_SHORT"),
          ("TOTAL STORE EXCESS INCL. PIPELINE", "EXCESS_TOTAL"), ("EXCESS IN STORE (PICKABLE)", "EXCESS"), ("EXCESS VALUE", "EXCESS_VALUE"),
          ("PLANNED OUT (IST LIST)", "OUT"), ("EXCESS LEFT", "LEFT"), ("NOTE", "FLAG")]


def export_xlsx(args, sheet) -> tuple[bytes, str]:
    """STORE WISE + STORE x MAJ CAT sheets for the page filters (sheet = ist._sheet)."""
    if _grid(args):
        return grid_export_xlsx(args, sheet)
    rows = sorted(_detail_rows(args), key=lambda d: (d["ST_CD"], -d["EXCESS"]))
    basis = "nosale" if args.get("basis") == "nosale" else "sale"
    wb = Workbook()
    ws = wb.active
    ws.title = "NOTES"
    for line in [["STORE EXCESS - ALL STORES (information only)"],
                 ["Stock date", f"{_C['as_of']:%d-%m-%Y}" if _C["as_of"] else ""],
                 ["Basis", "Excess AFTER keeping 30-day sale (what IST can send)" if basis == "sale" else "Excess BEFORE 30-day sale (stock + pipeline - MBQ)"],
                 ["Stock", "SLoc 0001 + 0002; pipeline (in transit + RDC / hub pending + PTL) counts as the store's stock; excess never more than stock"],
                 ["30-day sale kept", "Next 30 days plan sale; MBQ 0 category: higher of plan and actual last 30 days"],
                 ["MBQ 0, no sale 30D", "Included (whole stock)" if args.get("dead") == "1" else "Not included (not part of IST)"],
                 ["Store excess", "Sum of the store's categories in excess; a short category doesn't reduce it"],
                 ["Planned out", "Qty of that store x category in today's daily IST list (14:20 IST)"],
                 ["Segments", ", ".join(SEGS) + " only"],
                 ["Filters", ", ".join(f"{k}={args.get(k)}" for k in FILTERS if args.get(k)) or "none"]]:
        ws.append(line)
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 22, 110
    sheet(wb, "STORE WISE", _stores(rows), S_COLS)
    sheet(wb, "STORE x MAJ CAT", rows, C_COLS)
    art_sheet(wb, args, sheet)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), f"IST-STORE-EXCESS-{'AFTER' if basis == 'sale' else 'BEFORE'}-30D-SALE-{dt.datetime.now():%Y%m%d-%H%M}.xlsx"


# ---------------------------------------------------------------- grid level (user 03-11-2026)
# Excess of every store x major category x grid value (size, range segment, fit, colour ...), built daily by
# Desktop\INTER STORE TRANSFER\automation\ist_excess_grid_prep.py into PULSE.IST_EXCESS_GRID. Same rules per value:
#   excess = MAX(MIN(value stock + value pipeline - (MBQ + 30D sale kept) x contribution, value stock), 0)
# A value with no contribution while the grid has others = target 0 (NOT IN GRID, whole stock excess); no contribution
# for the grid at all, or no value on the article = not judged (left out). Read on demand (SQL, cached per query).
GRID_SRC = "V2RETAIL.PULSE.IST_EXCESS_GRID"
GRID_LABELS = {"SZ": "Size", "RNG_SEG": "Range segment", "MERGE_RNG_SEG": "Merged segment (EV / PSP)",
               "MERGE2_RNG_SEG": "Merged segment 2 (E / VP / SP)", "FIT": "Fit", "M_YARN_02": "Yarn",
               "WEAVE_2": "Weave / print", "CLR": "Colour", "FAB": "Fabric", "M_VND_CD": "Vendor"}
_GQ: "dict[tuple, list]" = {}      # (stamp, sql, params) -> rows; small FIFO cache
_GQ_MAX = 40
_GSTAMP = {"v": None, "t": 0.0}
GCOLS = {"from": "e.ST_CD", "maj_cat": "e.MAJ_CAT", "seg": "b.SEG", "div": 'b."DIV"', "from_zone": "b.ZONE_CODE",
         "from_region": "b.REGION_CODE"}


def _grid(args):
    g = (args.get("grid") or "").strip().upper()
    return g if g in GRID_LABELS else None


def _gstamp(cur):
    if time.time() - _GSTAMP["t"] > 120:
        _GSTAMP["v"] = cur.execute("SELECT LAST_ALTERED::VARCHAR FROM V2RETAIL.INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'PULSE' "
                                   "AND TABLE_NAME = 'IST_EXCESS_GRID'").fetchone()[0]
        _GSTAMP["t"] = time.time()
    return _GSTAMP["v"]


def _gq(sql, params):
    conn = data.connect()
    try:
        cur = conn.cursor()
        key = (_gstamp(cur), sql, tuple(sorted(params.items())))
        if key in _GQ:
            return _GQ[key]
        cur.execute(sql, params)
        cols = [c[0] for c in cur.description]
        rows = [dict(zip(cols, r)) for r in cur.fetchall()]
        for r in rows:
            for k, v in r.items():
                if v is not None and not isinstance(v, (str, int, float, dt.date)):
                    r[k] = float(v)
        if len(_GQ) >= _GQ_MAX:
            _GQ.pop(next(iter(_GQ)))
        _GQ[key] = rows
        return rows
    finally:
        conn.close()


def _gbase(args):
    """(WITH x AS (...) sql, params, basis) for the grid level: grid, basis, dead, page filters."""
    basis = "NOSALE" if args.get("basis") == "nosale" else "SALE"
    keep = "NVL(e.KEEP_SALE_GRID, 0)" if basis == "SALE" else "0"
    tot = (f"CASE WHEN e.NOTE IN ('NO VALUE', 'NO GRID CONT') THEN 0 WHEN e.NOTE = 'MBQ 0, NO SALE 30D' THEN e.STOCK_Q + e.PIPE_Q "
           f"ELSE GREATEST(e.STOCK_Q + e.PIPE_Q - e.MBQ * NVL(e.CONT, 0) - {keep}, 0) END")   # incl. pipeline (12-11-2026)
    w = ["e.GRID = %(grid)s", f"ROUND({tot}) > 0", f"UPPER(b.SEG) IN {SEG_SQL}"]
    p = {"grid": _grid(args)}
    if args.get("dead") != "1":
        w.append("e.NOTE <> 'MBQ 0, NO SALE 30D'")
    for k, col in GCOLS.items():
        v = (args.get(k) or "").strip()
        if v:
            vals = sorted({(x.strip().split(" ")[0] if k == "from" else x.strip()).upper() for x in v.split(",") if x.strip()})
            names = []
            for i, x in enumerate(vals):
                p[f"{k}{i}"] = x
                names.append(f"%({k}{i})s")
            w.append(f"UPPER({col}) IN ({', '.join(names)})")
    return (f"""WITH x AS (
        SELECT e.ST_CD, b.ST_NM, b.ZONE_CODE ZONE, b.REGION_CODE REGION, b.SEG, b."DIV", b.SUB_DIV, e.MAJ_CAT, e.VALUE,
               e.STOCK_Q STOCK, e.S0001, e.S0002, e.P_IT, e.P_RDC, e.P_HUB, e.P_PTL, e.PIPE_Q PIPE, e.STOCK_Q + e.PIPE_Q STK_PIPE, e.MBQ, e.KEEP_SALE, e.SALE_30D SALE30, ROUND(e.CONT, 4) CONT,
               ROUND(e.MBQ * NVL(e.CONT, 0), 1) MBQ_X_CONT, ROUND(e.KEEP_SALE * NVL(e.CONT, 0), 1) CAT_SALE_X_CONT,
               NVL(e.AUTO_SALE_GRID, 0) AUTO_SALE_GRID, NVL(e.KEEP_SALE_GRID, 0) KEEP_SALE_GRID,
               ROUND(e.MBQ * NVL(e.CONT, 0) + NVL(e.KEEP_SALE_GRID, 0), 1) KEEP_X_CONT,
               ROUND({tot}) EXCESS_TOTAL, ROUND(e.EXCESS_{basis}) EXCESS, ROUND(ROUND(e.EXCESS_{basis}) * e.STOCK_V / NULLIF(e.STOCK_Q, 0), 2) EXCESS_VALUE,
               e.NOTE FLAG, e.STOCK_DT
        FROM {GRID_SRC} e LEFT JOIN {SRC} b ON b.ST_CD = e.ST_CD AND b.MAJ_CAT = e.MAJ_CAT
        WHERE {" AND ".join(w)})""", p, basis)


def grid_excess(args) -> dict:
    base, p, _ = _gbase(args)
    stores = _gq(base + """ SELECT ST_CD, MAX(ST_NM) ST_NM, MAX(ZONE) ZONE, MAX(REGION) REGION, COUNT(DISTINCT MAJ_CAT) CATS,
        COUNT(*) VALS, SUM(IFF(FLAG = 'NOT IN GRID', 1, 0)) NIG_VALS, SUM(STOCK) STOCK, SUM(P_IT) P_IT, SUM(P_RDC) P_RDC,
        SUM(P_HUB) P_HUB, SUM(P_PTL) P_PTL, SUM(PIPE) PIPE, SUM(STK_PIPE) STK_PIPE, SUM(EXCESS_TOTAL) EXCESS_TOTAL, SUM(EXCESS) EXCESS,
        ROUND(SUM(EXCESS_VALUE), 2) EXCESS_VALUE, SUM(IFF(FLAG = 'NOT IN GRID', EXCESS, 0)) NIG_EXCESS, MAX(STOCK_DT) STOCK_DT
        FROM x GROUP BY 1 ORDER BY EXCESS DESC""", p)
    values = _gq(base + """ SELECT VALUE, COUNT(DISTINCT ST_CD) STORES, COUNT(*) LINES, SUM(EXCESS_TOTAL) EXCESS_TOTAL, SUM(EXCESS) EXCESS,
        ROUND(SUM(EXCESS_VALUE), 2) EXCESS_VALUE FROM x GROUP BY 1 ORDER BY EXCESS DESC""", p)
    det = args.get("detail")
    detail = None
    if det:
        detail = _gq(base + " SELECT * FROM x WHERE ST_CD = %(det)s ORDER BY EXCESS DESC", dict(p, det=det.split(" ")[0].upper()))
        for r in detail:
            r.pop("STOCK_DT", None)
    sd = max((s["STOCK_DT"] for s in stores if s.get("STOCK_DT")), default=None)
    stores = [{k: v for k, v in s.items() if k != "STOCK_DT"} for s in stores]
    return {"grid": _grid(args), "grid_label": GRID_LABELS[_grid(args)], "stores": stores, "values": values,
            "detail": detail,
            "total": {"stores": len(stores), "cats": sum(s["CATS"] for s in stores), "vals": sum(s["VALS"] for s in stores),
                      "excess": sum(s["EXCESS"] for s in stores), "excess_total": sum(s["EXCESS_TOTAL"] or 0 for s in stores),
                      "value": round(sum(s["EXCESS_VALUE"] or 0 for s in stores), 2),
                      "nig": sum(s["NIG_EXCESS"] for s in stores)},
            "as_of": f"{sd:%d-%m-%Y}" if sd else None}


GS_COLS = [("STORE", "ST_CD"), ("STORE NAME", "ST_NM"), ("ZONE", "ZONE"), ("REGION", "REGION"), ("MAJ CATS IN EXCESS", "CATS"),
           ("VALUE LINES IN EXCESS", "VALS"), ("OF WHICH NOT IN GRID", "NIG_VALS"), ("TTL STORE STOCK (0001+0002) OF THOSE LINES", "STOCK"),
           ("IN TRANSIT", "P_IT"), ("RDC PENDING", "P_RDC"), ("HUB PENDING", "P_HUB"), ("PTL", "P_PTL"), ("TTL PIPELINE", "PIPE"),
           ("TTL STORE STOCK + PIPELINE", "STK_PIPE"),
           ("TOTAL STORE EXCESS INCL. PIPELINE", "EXCESS_TOTAL"), ("EXCESS IN STORE (PICKABLE)", "EXCESS"), ("EXCESS VALUE", "EXCESS_VALUE"), ("EXCESS NOT IN GRID", "NIG_EXCESS")]
GV_COLS = [("MAJ CAT", "MAJ_CAT"), ("SEASON", "SEASON"), ("VALUE", "VALUE"), ("STORES", "STORES"), ("TTL STORE STOCK (0001+0002)", "STOCK"),
           ("IN TRANSIT", "P_IT"), ("RDC PENDING", "P_RDC"), ("HUB PENDING", "P_HUB"), ("PTL", "P_PTL"), ("TTL PIPELINE", "PIPE"),
           ("TTL STORE STOCK + PIPELINE", "STK_PIPE"), ("EXCESS QTY", "EXCESS"),
           ("EXCESS VALUE", "EXCESS_VALUE")]


def _gd_cols(label):
    return [("STORE", "ST_CD"), ("STORE NAME", "ST_NM"), ("ZONE", "ZONE"), ("REGION", "REGION"), ("SEG", "SEG"), ("DIV", "DIV"),
            ("SUB DIV", "SUB_DIV"), ("MAJ CAT", "MAJ_CAT"), ("SEASON", "SEASON"), (label.upper(), "VALUE"), ("CONTRIBUTION", "CONT"),
            ("0001", "S0001"), ("0002", "S0002"), ("TTL STORE STOCK (0001+0002)", "STOCK"), ("IN TRANSIT", "P_IT"),
            ("RDC PENDING", "P_RDC"), ("HUB PENDING", "P_HUB"), ("PTL", "P_PTL"), ("TTL PIPELINE", "PIPE"),
            ("TTL STORE STOCK + PIPELINE", "STK_PIPE"), ("CAT MBQ", "MBQ"),
            ("CAT MAX SALE PLAN KEPT", "KEEP_SALE"), ("MBQ x CONT", "MBQ_X_CONT"), ("CAT SALE KEPT x CONT", "CAT_SALE_X_CONT"),
            ("GRID AUTO SALE PLAN", "AUTO_SALE_GRID"), ("GRID SALE KEPT (MAX)", "KEEP_SALE_GRID"),
            ("TOTAL KEPT (MBQ x CONT + GRID SALE KEPT)", "KEEP_X_CONT"),
            ("TOTAL STORE EXCESS INCL. PIPELINE", "EXCESS_TOTAL"), ("EXCESS IN STORE (PICKABLE)", "EXCESS"), ("EXCESS VALUE", "EXCESS_VALUE"), ("NOTE", "FLAG")]


def grid_export_xlsx(args, sheet) -> tuple[bytes, str]:
    g = _grid(args)
    label = GRID_LABELS[g]
    base, p, basis = _gbase(args)
    stores = grid_excess(args)["stores"]
    mv = _gq(base + """ SELECT MAJ_CAT, VALUE, COUNT(DISTINCT ST_CD) STORES, SUM(STOCK) STOCK, SUM(P_IT) P_IT, SUM(P_RDC) P_RDC,
        SUM(P_HUB) P_HUB, SUM(P_PTL) P_PTL, SUM(PIPE) PIPE, SUM(STK_PIPE) STK_PIPE, SUM(EXCESS) EXCESS,
        ROUND(SUM(EXCESS_VALUE), 2) EXCESS_VALUE FROM x GROUP BY 1, 2 ORDER BY 1, EXCESS DESC""", p)
    rows = _gq(base + " SELECT * EXCLUDE (STOCK_DT) FROM x ORDER BY ST_CD, MAJ_CAT, EXCESS DESC LIMIT 1000000", p)
    wb = Workbook()
    ws = wb.active
    ws.title = "NOTES"
    for line in [[f"STORE EXCESS - ALL STORES - {label.upper()} LEVEL (information only)"],
                 ["Basis", "Excess AFTER keeping 30-day sale (what IST can send)" if basis == "SALE" else "Excess BEFORE 30-day sale"],
                 ["Rule", f"Per store x major category x {label.lower()}: excess = MAX(MIN(stock + pipeline - "
                          + ("(MBQ + 30D sale kept)" if basis == "SALE" else "MBQ") + " x contribution, stock), 0)"],
                 ["Stock", "SLoc 0001 + 0002 of the articles with that value; pipeline (in transit + RDC / hub pending + PTL) counts as own stock"],
                 ["Contribution", "Size: budget size contribution; other grids: ARS contribution master (store row, else company level)"],
                 ["NOT IN GRID", "The category has contributions for this grid but not for this value: target 0, the whole stock of the value is excess"],
                 ["Left out", "Grid with no contribution at all for the store x category, or articles with no value (not judged)"],
                 ["Totals", "A value's excess is not offset by a short value, so the total can be above the category level excess"],
                 ["MBQ 0, no sale 30D", "Included (whole stock)" if args.get("dead") == "1" else "Not included"],
                 ["Segments", ", ".join(SEGS) + " only"],
                 ["Filters", ", ".join(f"{k}={args.get(k)}" for k in FILTERS if args.get(k)) or "none"],
                 ["Rows", f"{len(rows):,} store x category x value rows" + (" (first 1,000,000 - filter to see the rest)" if len(rows) >= 1000000 else "")]]:
        ws.append(line)
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 22, 120
    sheet(wb, "STORE WISE", stores, GS_COLS)
    sheet(wb, f"MAJ CAT x {label.upper()}"[:31], mv, GV_COLS)
    sheet(wb, f"STORE x CAT x {label.upper()}"[:31], rows, _gd_cols(label))
    art_sheet(wb, args, sheet)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), f"IST-STORE-EXCESS-{g}-{'AFTER' if basis == 'SALE' else 'BEFORE'}-30D-SALE-{dt.datetime.now():%Y%m%d-%H%M}.xlsx"


# ---------------------------------------------------------------- variant article level (user 05-11-2026: "in store excess
# i also need store, maj cat, grid and variant article"). PULSE.IST_EXCESS_ART (built by ist_excess_grid_prep.py) has one
# row per store x variant article with SLoc 0001 + 0002 stock and every grid value. The excess of a line (store x maj cat,
# or store x maj cat x grid value) is given to its articles in PICK_ORD order - generic article not sold at the store in
# 30 days first, then slowest (generic article stock / 30-day sale), then biggest stock - each article up to its stock.
ART_SRC = "V2RETAIL.PULSE.IST_EXCESS_ART"
ART_ROWS_MAX = 200000      # Excel article sheet cap (all rows: CSV download)
ACOLS = {"from": "b.ST_CD", "maj_cat": "b.MAJ_CAT", "seg": "b.SEG", "div": 'b."DIV"', "from_zone": "b.ZONE_CODE",
         "from_region": "b.REGION_CODE"}


def _cat_base(args):
    """WITH x AS (...) = store x maj cat lines in excess (same rule as _calc, in SQL) for the page filters."""
    sale = args.get("basis") != "nosale"
    dead = args.get("dead") == "1"
    w = [f"UPPER(b.SEG) IN {SEG_SQL}", "GREATEST(NVL(b.STOCK_Q_0001, 0), 0) + GREATEST(NVL(b.STOCK_Q_0002, 0), 0) > 0"]
    p = {}
    for k, col in ACOLS.items():
        v = (args.get(k) or "").strip()
        if v:
            vals = sorted({(x.strip().split(" ")[0] if k == "from" else x.strip()).upper() for x in v.split(",") if x.strip()})
            for i, x in enumerate(vals):
                p[f"{k}{i}"] = x
            w.append(f"UPPER({col}) IN ({', '.join(f'%({k}{i})s' for i in range(len(vals)))})")
    wp = "b.PLAN_SEASON IN ('W', 'PW')"   # 12-11-2026: W / PW sender MBQ 0, keeps the sale plan only
    mq = f"IFF({wp}, 0, NVL(b.MBQ_BGT, 0))"
    keep = f"IFF({mq} > 0 OR {wp}, NVL(b.PLAN_SALE_30D, 0), GREATEST(NVL(b.PLAN_SALE_30D, 0), NVL(b.SALE_Q_L30D, 0)))"
    stk = "(GREATEST(NVL(b.STOCK_Q_0001, 0), 0) + GREATEST(NVL(b.STOCK_Q_0002, 0), 0))"
    ex = (f"CASE WHEN {mq} <= 0 AND NVL(b.SALE_Q_L30D, 0) <= 0 AND NOT {wp} THEN {stk if dead else 'NULL'} "
          f"ELSE GREATEST(LEAST({stk} + NVL(b.PIPE_Q, 0) - {mq} - {keep if sale else '0'}, {stk}), 0) END")
    return f"""WITH x AS (
        SELECT b.ST_CD, b.ST_NM, b.ZONE_CODE ZONE, b.REGION_CODE REGION, b.SEG, b."DIV", b.SUB_DIV, b.MAJ_CAT,
               NULL::VARCHAR VALUE, ROUND({ex}) EXCESS,
               CASE WHEN {mq} <= 0 AND NVL(b.SALE_Q_L30D, 0) <= 0 AND NOT {wp} THEN 'MBQ 0, NO SALE 30D'
                    WHEN {mq} <= 0 AND NOT {wp} THEN 'MBQ 0, SELLING' ELSE '' END FLAG
        FROM {SRC} b WHERE {" AND ".join(w)} AND ROUND({ex}) > 0)""", p


def _art_sql(args, store=None):
    """(sql, params): variant articles carrying the excess of the filtered lines (optionally one store)."""
    g = _grid(args)
    if g:
        base, p, _ = _gbase(args)
        vcol = f"a.{g}"
    else:
        base, p = _cat_base(args)
        vcol = "NULL::VARCHAR"
    sw = ""
    if store:
        p = dict(p, ast=store.split(" ")[0].upper())
        sw = " WHERE a.ST_CD = %(ast)s"
    part = "a.ST_CD, a.MAJ_CAT" + (f", {vcol}" if g else "")
    sql = base + f""",
    l AS (SELECT ST_CD, MAJ_CAT, VALUE, MAX(ST_NM) ST_NM, MAX(ZONE) ZONE, MAX(REGION) REGION, MAX(SEG) SEG, MAX("DIV") "DIV",
                 MAX(SUB_DIV) SUB_DIV, SUM(EXCESS) LINE_EXCESS, MAX(FLAG) FLAG FROM x GROUP BY 1, 2, 3),
    y AS (SELECT l.ST_CD, l.ST_NM, l.ZONE, l.REGION, l.SEG, l."DIV", l.SUB_DIV, l.MAJ_CAT, l.VALUE, a.VAR_ARTICLE,
                 a.GEN_ART_NUMBER, a.GEN_ART_DESC, a.COLOR, a.SZ, a.RNG_SEG, a.MERGE_RNG_SEG, a.MERGE2_RNG_SEG, a.FIT, a.M_YARN_02,
                 a.WEAVE_2, a.CLR, a.FAB, a.M_VND_CD, a.S0001, a.S0002, a.STOCK_Q STOCK, a.GENART_STOCK, a.GENART_SALE_L30D,
                 a.PICK_ORD, l.LINE_EXCESS, l.FLAG,
                 LEAST(a.STOCK_Q, GREATEST(l.LINE_EXCESS - (SUM(a.STOCK_Q) OVER (PARTITION BY {part} ORDER BY a.PICK_ORD
                       ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) - a.STOCK_Q), 0)) EXCESS,
                 a.STOCK_V / NULLIF(a.STOCK_Q, 0) UV
          FROM (SELECT * FROM {ART_SRC} a{sw}) a
          JOIN l ON l.ST_CD = a.ST_CD AND l.MAJ_CAT = a.MAJ_CAT{f" AND l.VALUE = {vcol}" if g else ""})
    SELECT * EXCLUDE (UV), ROUND(EXCESS * UV, 2) EXCESS_VALUE FROM y WHERE EXCESS > 0
    ORDER BY ST_CD, MAJ_CAT, VALUE, PICK_ORD"""
    return sql, p


def articles(args) -> dict:
    """Variant articles in excess for one store (detail=<store>), for the page's article view."""
    det = (args.get("detail") or "").strip()
    if not det:
        return {"rows": [], "total": 0}
    sql, p = _art_sql(args, det)
    rows = _gq(sql, p)
    return {"rows": rows[:20000], "total": len(rows), "excess": sum(r["EXCESS"] or 0 for r in rows),
            "articles": len({r["VAR_ARTICLE"] for r in rows}), "grid": _grid(args),
            "grid_label": GRID_LABELS.get(_grid(args) or "", "")}


def art_cols(label=None):
    return ([("STORE", "ST_CD"), ("STORE NAME", "ST_NM"), ("ZONE", "ZONE"), ("REGION", "REGION"), ("SEG", "SEG"), ("DIV", "DIV"),
             ("SUB DIV", "SUB_DIV"), ("MAJ CAT", "MAJ_CAT"), ("SEASON", "SEASON")] + ([(f"{label.upper()} (LINE)", "VALUE")] if label else []) +
            [("VARIANT ARTICLE", "VAR_ARTICLE"), ("GEN ARTICLE", "GEN_ART_NUMBER"), ("GEN ARTICLE DESC", "GEN_ART_DESC"),
             ("COLOR", "COLOR"), ("SIZE", "SZ"), ("RANGE SEGMENT", "RNG_SEG"), ("MERGED SEGMENT (EV / PSP)", "MERGE_RNG_SEG"),
             ("MERGED SEGMENT 2 (E / VP / SP)", "MERGE2_RNG_SEG"), ("FIT", "FIT"), ("YARN", "M_YARN_02"),
             ("WEAVE / PRINT", "WEAVE_2"), ("ARS COLOUR", "CLR"), ("FABRIC", "FAB"), ("VENDOR", "M_VND_CD"),
             ("0001", "S0001"), ("0002", "S0002"), ("ARTICLE STOCK (0001+0002)", "STOCK"), ("GEN ART STOCK AT STORE", "GENART_STOCK"),
             ("GEN ART SALE 30D AT STORE", "GENART_SALE_L30D"), ("PICK ORDER IN CAT", "PICK_ORD"),
             ("LINE EXCESS QTY", "LINE_EXCESS"), ("ARTICLE EXCESS QTY", "EXCESS"), ("ARTICLE EXCESS VALUE", "EXCESS_VALUE"),
             ("NOTE", "FLAG")])


def art_sheet(wb, args, sheet):
    """Adds the STORE x CAT x ARTICLE sheet (first ART_ROWS_MAX rows) to an excess workbook."""
    g = _grid(args)
    sql, p = _art_sql(args)
    conn = data.connect()
    try:
        cur = conn.cursor()
        cur.execute(sql + f" LIMIT {ART_ROWS_MAX + 1}", p)
        cols = [c[0] for c in cur.description]
        rows = [dict(zip(cols, r)) for r in cur]
    finally:
        conn.close()
    more = len(rows) > ART_ROWS_MAX
    title = (f"STORE x CAT x {GRID_LABELS[g].upper()} x ART" if g else "STORE x CAT x VAR ARTICLE")[:31]
    sheet(wb, title, rows[:ART_ROWS_MAX], art_cols(GRID_LABELS[g] if g else None))
    wb["NOTES"].append(["Variant articles", "A line's excess is given to its articles: generic article not sold at the store in 30 days "
                        "first, then slowest (generic article stock / 30-day sale), then biggest stock - each up to its own stock"
                        + (f". Only the first {ART_ROWS_MAX:,} article rows here - use the 'Variant articles CSV' button for all" if more else "")])


def art_csv(args):
    """Streams every variant article row of the filtered excess as CSV (no row cap)."""
    import csv
    g = _grid(args)
    cols = art_cols(GRID_LABELS[g] if g else None)
    sql, p = _art_sql(args)

    import ist   # season map (MAJ_CAT -> SEASON)

    def gen():
        conn = data.connect()
        try:
            cur = conn.cursor()
            cur.execute(sql, p)
            ix = {c[0]: i for i, c in enumerate(cur.description)}
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow([h for h, _ in cols])
            while True:
                batch = cur.fetchmany(20000)
                if not batch:
                    break
                for r in batch:
                    w.writerow([ist.season(r[ix["MAJ_CAT"]]) if k == "SEASON" and k not in ix
                                else "" if r[ix[k]] is None else r[ix[k]] for _, k in cols])
                yield buf.getvalue()
                buf.seek(0)
                buf.truncate()
            yield buf.getvalue()
        finally:
            conn.close()
    basis = "AFTER" if args.get("basis") != "nosale" else "BEFORE"
    return gen(), f"IST-STORE-EXCESS-ARTICLES-{g or 'MAJCAT'}-{basis}-30D-SALE-{dt.datetime.now():%Y%m%d-%H%M}.csv"
