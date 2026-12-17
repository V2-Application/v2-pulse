"""Inter Store Transfer module: excess -> short store transfers by major category, nearest store first.
Same data as V2Pulse central folder "Inter Store Transfer" (PULSE.V_CO_IST_TRANSFER / _DONOR / _RECEIVER, rebuilt daily
14:20 IST by Desktop\\INTER STORE TRANSFER\\automation\\ist_nearest_first.py). View only - nothing is posted in SAP."""
from __future__ import annotations

import datetime as dt
import io
import threading
import time

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import data
import ist_grid

VIEW = "V2RETAIL.PULSE.V_CO_IST_TRANSFER"
ART = "V2RETAIL.PULSE.IST_NEAREST_FIRST_ART"   # line x article split, rebuilt 14:30 IST by ist_article_split.py
ART_COLS = ["NEAREST_RANK", "FROM_ST_CD", "TO_ST_CD", "MAJ_CAT", "KM", "LINE_QTY", "PICK_SEQ", "GEN_ART", "ARTICLE",
            "ARTICLE_DESC", "COLOR", "SIZE", "QTY", "VALUE", "FROM_ART_STOCK", "FROM_ART_0001", "FROM_ART_0002",
            "FROM_GENART_STOCK", "FROM_GENART_SALE_L30D", "TO_GENART_STOCK",
            "TO_GENART_SALE_L30D", "PICK_RULE", "STOCK_DT"]
SIZE = "V2RETAIL.PULSE.V_CO_IST_SIZE"   # line x size of the daily article list + size target / need (budget size cont)
ART_MAX = 5000                 # article rows sent to the browser per request (Excel has all)
TTL = 24 * 3600                # cache age limit; the warm-up thread below reloads as soon as the daily tables change
WARM_EVERY = 600               # seconds between checks of the source tables' LAST_ALTERED
COLS = ["FROM_ST_CD", "FROM_ST_NM", "FROM_ZONE", "FROM_REGION", "TO_ST_CD", "TO_ST_NM", "TO_ZONE", "TO_REGION",
        "TO_HUB", "TO_HUB_NAME", "ZONE_MATCH", "SEG", "DIV", "SUB_DIV", "MAJ_CAT", "SZ", "KM", "KM_BAND", "NEAREST_RANK", "QTY",
        "FROM_STOCK", "FROM_STOCK_0001", "FROM_STOCK_0002", "FROM_PIPELINE", "FROM_MBQ",
        "FROM_SALE_30D", "FROM_BGT_SALE", "FROM_AUTO_SALE", "FROM_EXCESS_NO_SALE", "FROM_EXCESS", "TO_STOCK", "TO_STOCK_0001", "TO_STOCK_0002",
        "TO_PIPELINE", "TO_PIPE_INTRANSIT", "TO_PIPE_RDC_PRD", "TO_PIPE_HUB_PRD", "TO_PIPE_PTL", "TO_MBQ", "TO_SHORT",
        "STOCK_VALUE", "EXTRA_SALE_30D",
        "FROM_SZ_CONT", "FROM_SZ_STOCK", "FROM_SZ_PIPE", "FROM_SZ_KEEP", "FROM_SZ_EXCESS", "TO_SZ_CONT", "TO_SZ_STOCK", "TO_SZ_PIPE", "TO_SZ_MBQ", "TO_SZ_SHORT"]   # size-level lines (13-11-2026)
# filter key (query string) -> column
FILTERS = {"from": "FROM_ST_CD", "to": "TO_ST_CD", "maj_cat": "MAJ_CAT", "div": "DIV", "seg": "SEG",
           "from_zone": "FROM_ZONE", "from_region": "FROM_REGION", "to_zone": "TO_ZONE", "km_band": "KM_BAND",
           "to_hub": "TO_HUB", "season": "SEASON", "to_type": "TO_TYPE", "size": "SZ"}
# output columns: SEASON (major category season, user 12-11-2026) right after MAJ_CAT
OUT_COLS = COLS[:COLS.index("MAJ_CAT") + 1] + ["SEASON"] + COLS[COLS.index("MAJ_CAT") + 1:] + ["TO_TYPE", "FROM_EXCESS_TOTAL", "FROM_MAX_SALE", "FROM_SALE_LEV",
                  "TO_ALC_DAYS", "TO_SALE_PD", "TO_ALC_MBQ", "TO_ALC_SHORT"]   # receiving store allocation MBQ (12-11-2026)
RDC_RANK0 = 900000   # RDC lines (user 12-11-2026: leftover excess in the transfer list) get ranks 900001...
SEASON_SQL = ("SELECT TRIM(MAJ_CAT), MAX(NULLIF(TRIM(SSN), '')) FROM V2RETAIL.AKS_SILVER.SLV_DIM_PRODUCT "
              "WHERE MAJ_CAT IS NOT NULL GROUP BY 1")   # one season per maj cat (A/W/S/PW/OC...), same as RDC inventory vertical

_CACHE = {"at": 0.0, "data": None}
_ART = {"at": 0.0, "data": None}
_SZ = {"at": 0.0, "data": None}
_SSN = {"at": 0.0, "data": {}}
_RDC = {"at": 0.0, "data": None}
RDC_TABLE = "V2RETAIL.PULSE.IST_TO_RDC"   # leftover excess -> store's tagged RDC (user 12-11-2026, ist_nearest_first.py)
RDC_COLS = ["ST_CD", "ST_NM", "ZONE", "REGION", "SEG", "DIV", "SUB_DIV", "MAJ_CAT", "PLAN_SEASON", "STOCK", "STOCK_0001",
            "STOCK_0002", "PIPELINE", "MBQ", "BGT_SALE", "AUTO_SALE", "SALE_KEPT", "SALE_L30D", "EXCESS", "QTY_TO_STORES",
            "QTY_TO_RDC", "RDC_CD", "RDC_SOURCE", "VALUE_TO_RDC", "SZ", "SZ_CONT", "SZ_STOCK", "SZ_PIPE", "SZ_KEEP"]
RDC_FILTERS = {"size": "SZ", "from": "ST_CD", "maj_cat": "MAJ_CAT", "seg": "SEG", "div": "DIV", "from_zone": "ZONE",
               "from_region": "REGION", "season": "PLAN_SEASON"}
_LOCK = threading.RLock()   # re-entrant: load() reads the RDC lines (load_rdc) while holding it


def seasons(force=False) -> dict:
    """MAJ_CAT -> season code (AKS_SILVER.SLV_DIM_PRODUCT.SSN); 'NA' when the major category has none."""
    if force or not _SSN["data"] or time.time() - _SSN["at"] > TTL:
        conn = data.connect()
        try:
            m = {str(k).upper(): v for k, v in conn.cursor().execute(SEASON_SQL).fetchall() if k}
        finally:
            conn.close()
        _SSN.update(at=time.time(), data=m)
    return _SSN["data"]


def season(mj) -> str:
    return seasons().get(str(mj or "").strip().upper()) or "NA"


def _num(v):
    return float(v) if v is not None and not isinstance(v, str) else v


def _plan(pid):
    p = ist_grid.get(pid)
    if not p:
        raise KeyError("Grid plan not found or not finished - build it again")
    return p


def _stamp():
    """LAST_ALTERED of the daily tables behind the list / articles / sizes (changes once a day)."""
    conn = data.connect()
    try:
        return conn.cursor().execute(
            "SELECT LISTAGG(TABLE_NAME || '=' || LAST_ALTERED::VARCHAR, ',') WITHIN GROUP (ORDER BY TABLE_NAME) "
            "FROM V2RETAIL.INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'PULSE' AND TABLE_NAME IN "
            "('IST_NEAREST_FIRST', 'IST_NEAREST_FIRST_ART', 'IST_GRID_NEED', 'IST_TO_RDC')").fetchone()[0]
    finally:
        conn.close()


def start_warm():
    """Background thread (23-10-2026, page was slow): fill the caches at portal start and reload them when the daily
    tables change, so a page request never waits for Snowflake."""
    import ist_masters

    def run():
        last = None
        while True:
            try:
                s = _stamp()
                if s != last:
                    t0 = time.time()
                    load(force=True)
                    load_art(force=True)
                    load_size(force=True)
                    load_rdc(force=True)
                    ist_masters.catalogue("ist", force=True)
                    ist_masters.catalogue("ist0005", force=True)
                    last = s
                    print(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} IST caches warmed in {time.time() - t0:.0f}s", flush=True)
            except Exception as e:  # keep trying; requests still load on demand
                print(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} IST cache warm failed: {type(e).__name__}: {e}", flush=True)
            time.sleep(WARM_EVERY)
    threading.Thread(target=run, daemon=True, name="ist-warm").start()


def load(force=False, plan=None) -> dict:
    """Transfer list as {cols, rows, refreshed, loaded_at}; cached for TTL seconds. plan = grid plan id built on the page."""
    if plan and plan != "daily":
        p = _plan(plan)
        r = p["result"]
        return {"cols": OUT_COLS + ["CAT_QTY"],
                "rows": _with_total(OUT_COLS + ["CAT_QTY"],
                                    [[season(l.get("MAJ_CAT")) if c == "SEASON" else "STORE" if c == "TO_TYPE" else l.get(c)
                                      for c in OUT_COLS + ["CAT_QTY"]] for l in r["lines"]]), "seasons": seasons(),
                "refreshed": f"GRID PLAN ({ist_grid.label(p)}) built {p['done_at']:%d-%m-%Y %H:%M} by {p['user']}, "
                             f"stock {r['stock_dt']:%d-%m-%Y}",
                "loaded_at": f"{dt.datetime.now():%d-%m-%Y %H:%M}", "plan": ist_grid._public(p)}
    with _LOCK:
        if not force and _CACHE["data"] and time.time() - _CACHE["at"] < TTL:
            return _CACHE["data"]
        conn = data.connect()
        try:
            cur = conn.cursor()
            cur.execute(f"SELECT {', '.join(COLS)}, LAST_REFRESHED FROM {VIEW} ORDER BY NEAREST_RANK")
            raw = cur.fetchall()
        finally:
            conn.close()
        si = COLS.index("MAJ_CAT") + 1
        ssn = seasons(force=force)
        rows = []
        for r in raw:
            v = [_num(x) for x in r[:-1]]
            rows.append(v[:si] + [ssn.get(str(v[si - 1] or "").strip().upper()) or "NA"] + v[si:] + ["STORE"] + [None] * 7)
        rows += _rdc_lines(force)
        _with_total(OUT_COLS, rows)
        res = {"cols": OUT_COLS, "rows": rows, "seasons": ssn, "refreshed": raw[0][-1] if raw else None,
               "loaded_at": f"{dt.datetime.now():%d-%m-%Y %H:%M}"}
        _CACHE.update(at=time.time(), data=res)
        return res


def load_art(force=False) -> dict:
    """Article split as {rank: [row dict, ...]} (pick order), cached for TTL seconds."""
    with _LOCK:
        if not force and _ART["data"] is not None and time.time() - _ART["at"] < TTL:
            return _ART["data"]
        conn = data.connect()
        try:
            cur = conn.cursor()
            cur.execute(f"SELECT {', '.join(ART_COLS)} FROM {ART} ORDER BY NEAREST_RANK, PICK_SEQ")
            raw = cur.fetchall()
        finally:
            conn.close()
        by = {}
        for r in raw:
            d = dict(zip(ART_COLS, (_num(v) for v in r[:-1])))
            d["STOCK_DT"] = f"{r[-1]:%d-%m-%Y}" if r[-1] else None
            by.setdefault(int(d["NEAREST_RANK"]), []).append(d)
        _ART.update(at=time.time(), data=by)
        return by


def load_size(force=False) -> dict:
    """Daily line x size rows as {rank: [row dict, ...]}, cached for TTL seconds."""
    with _LOCK:
        if not force and _SZ["data"] is not None and time.time() - _SZ["at"] < TTL:
            return _SZ["data"]
        conn = data.connect()
        try:
            cur = conn.cursor()
            cur.execute(f"SELECT {', '.join(ist_grid.SIZE_COLS)} FROM {SIZE} ORDER BY NEAREST_RANK, QTY DESC")
            raw = cur.fetchall()
        finally:
            conn.close()
        by = {}
        for r in raw:
            d = dict(zip(ist_grid.SIZE_COLS, (_num(v) for v in r)))
            by.setdefault(int(d["NEAREST_RANK"]), []).append(d)
        _SZ.update(at=time.time(), data=by)
        return by


def load_rdc(force=False) -> list:
    """Leftover-to-RDC rows (store x major category), cached for TTL seconds."""
    with _LOCK:
        if not force and _RDC["data"] is not None and time.time() - _RDC["at"] < TTL:
            return _RDC["data"]
        conn = data.connect()
        try:
            cur = conn.cursor()
            cur.execute(f"SELECT {', '.join(RDC_COLS)} FROM {RDC_TABLE} ORDER BY QTY_TO_RDC DESC")
            rows = [dict(zip(RDC_COLS, (_num(v) for v in r))) for r in cur.fetchall()]
        finally:
            conn.close()
        for r in rows:
            r["MAX_SALE"] = max(r["BGT_SALE"] or 0, r["AUTO_SALE"] or 0)
            r["SALE_LEV"] = leverage(r["MAX_SALE"], r["PLAN_SEASON"])
            r["EXCESS_TOTAL"] = max(round((r["STOCK"] or 0) + (r["PIPELINE"] or 0) - (r["MBQ"] or 0) - (r["SALE_KEPT"] or 0)), 0)
        _RDC.update(at=time.time(), data=rows)
        return rows


_ALCM = {"at": 0.0, "data": {}, "days": {}, "file": None, "mtime": None}
ALC_SRC = "V2RETAIL.PULSE.ALC_ST_MJ_LATEST"   # allocation report: sale per day PD_SALE_BGT_Q (store x maj cat)
ALC_DAYS_DIR = "C:/Users/anupam.singh/Desktop/ALC-MASTER"   # user's allocation days master (store: ALLOCATION DAYS)
LEV_DAYS = 7   # leverage days added to the allocation days (user 12-11-2026)


def _alc_days() -> dict:
    """store -> ALLOCATION DAYS from the newest .xlsx in Desktop/ALC-MASTER (re-read when the file changes)."""
    import glob, os
    from openpyxl import load_workbook
    files = sorted(glob.glob(os.path.join(ALC_DAYS_DIR, "*.xlsx")), key=os.path.getmtime)
    if not files:
        return {}
    f = files[-1]
    mt = os.path.getmtime(f)
    if _ALCM["file"] != f or _ALCM["mtime"] != mt:
        ws = load_workbook(f, read_only=True, data_only=True).worksheets[0]
        rows = ws.iter_rows(values_only=True)
        h = [str(x or "").strip().upper() for x in next(rows)]
        si, di = h.index("ST_CD"), h.index("ALLOCATION DAYS")
        _ALCM["days"] = {str(r[si]).strip().upper(): float(r[di]) for r in rows
                         if r and r[si] and isinstance(r[di], (int, float))}
        _ALCM.update(file=f, mtime=mt)
    return _ALCM["days"]


ALC_PD_DIR = "C:/Users/anupam.singh/Desktop/ALC-PER DAY SALE"   # user's allocation per day sale plan master (12-11-2026)


def alc_master(force=False) -> dict:
    """(store, maj cat) -> sale per day (SAL_PD) from the newest .xlsx in Desktop/ALC-PER DAY SALE (columns WERKS,
    MAJ_CAT, SAL_PD); re-read when the file changes."""
    import glob, os
    from openpyxl import load_workbook
    files = sorted(glob.glob(os.path.join(ALC_PD_DIR, "*.xlsx")), key=os.path.getmtime)
    if not files:
        return {}
    f = files[-1]
    mt = os.path.getmtime(f)
    if force or _ALCM.get("pd_file") != f or _ALCM.get("pd_mtime") != mt:
        ws = load_workbook(f, read_only=True, data_only=True).worksheets[0]
        rows = ws.iter_rows(values_only=True)
        h = [str(x or "").strip().upper() for x in next(rows)]
        si, ci, pi = h.index("WERKS"), h.index("MAJ_CAT"), h.index("SAL_PD")
        m = {}
        for r in rows:
            if r and r[si] and r[ci] and isinstance(r[pi], (int, float)):
                m[(str(r[si]).strip().upper(), str(r[ci]).strip())] = float(r[pi])
        _ALCM.update(data=m, pd_file=f, pd_mtime=mt, at=time.time())
    return _ALCM["data"]


def alc_fields(st, mj, mbq, stock, pipe) -> dict:
    """ALC MBQ = MBQ + (allocation days + 7 leverage days) x sale per day; allocation short = ALC MBQ - stock - pipeline."""
    st = str(st or "").upper()
    days = _alc_days().get(st)
    pd = alc_master().get((st, mj))
    if days is None or pd is None:
        return {"ALC_DAYS": days, "SALE_PD": pd, "ALC_MBQ": None, "ALC_SHORT": None}
    am = round((mbq or 0) + (days + LEV_DAYS) * pd)
    return {"ALC_DAYS": days, "SALE_PD": round(pd, 2), "ALC_MBQ": am,
            "ALC_SHORT": max(round(am - (stock or 0) - (pipe or 0)), 0)}


def leverage(m, ssn=None):
    """Sale plan leverage (user 12-11-2026), W / PW season only: max sale <= 100 pc -> 150%, > 100 - 200 -> 130%,
    > 200 -> 120%; other seasons 100%."""
    if ssn not in ("W", "PW"):
        return 1.0
    return 1.5 if m <= 100 else 1.3 if m <= 200 else 1.2


def _with_total(cols, rows):
    """Fill FROM_EXCESS_TOTAL = MAX(stock + pipeline - MBQ - sale kept, 0), not capped at stock (user 12-11-2026)."""
    ix = {c: i for i, c in enumerate(cols)}
    t = ix["FROM_EXCESS_TOTAL"]
    for r in rows:
        m = max(r[ix["FROM_BGT_SALE"]] or 0, r[ix["FROM_AUTO_SALE"]] or 0)
        r[ix["FROM_MAX_SALE"]] = m
        r[ix["FROM_SALE_LEV"]] = leverage(m, r[ix["SEASON"]])
        if r[ix["TO_TYPE"]] != "RDC":
            a = alc_fields(r[ix["TO_ST_CD"]], r[ix["MAJ_CAT"]], r[ix["TO_MBQ"]], r[ix["TO_STOCK"]], r[ix["TO_PIPELINE"]])
            r[ix["TO_ALC_DAYS"]], r[ix["TO_SALE_PD"]], r[ix["TO_ALC_MBQ"]], r[ix["TO_ALC_SHORT"]] = (
                a["ALC_DAYS"], a["SALE_PD"], a["ALC_MBQ"], a["ALC_SHORT"])
        r[t] = max(round((r[ix["FROM_STOCK"]] or 0) + (r[ix["FROM_PIPELINE"]] or 0) - (r[ix["FROM_MBQ"]] or 0)
                         - (r[ix["FROM_SALE_30D"]] or 0)), 0)
    return rows


def _rdc_lines(force=False) -> list:
    """Leftover-to-RDC rows as transfer-list rows (OUT_COLS order): last line of each store x major category,
    TO = the store's tagged RDC, TO_TYPE RDC (user 12-11-2026)."""
    out = []
    for i, r in enumerate(sorted(load_rdc(force=force), key=lambda r: (r["ST_CD"], r["MAJ_CAT"], r["SZ"] or "")), 1):
        stk, pipe, mbq = r["STOCK"] or 0, r["PIPELINE"] or 0, r["MBQ"] or 0
        d = {"FROM_ST_CD": r["ST_CD"], "FROM_ST_NM": r["ST_NM"], "FROM_ZONE": r["ZONE"], "FROM_REGION": r["REGION"],
             "TO_ST_CD": r["RDC_CD"] or "NOT TAGGED", "TO_ST_NM": "RDC (leftover excess)", "ZONE_MATCH": "TO RDC",
             "SEG": r["SEG"], "DIV": r["DIV"], "SUB_DIV": r["SUB_DIV"], "MAJ_CAT": r["MAJ_CAT"], "SEASON": r["PLAN_SEASON"],
             "KM": None, "KM_BAND": "08. TO RDC", "NEAREST_RANK": RDC_RANK0 + i, "QTY": r["QTY_TO_RDC"],
             "FROM_STOCK": stk, "FROM_STOCK_0001": r["STOCK_0001"], "FROM_STOCK_0002": r["STOCK_0002"],
             "FROM_PIPELINE": pipe, "FROM_MBQ": mbq, "FROM_SALE_30D": r["SALE_KEPT"], "FROM_BGT_SALE": r["BGT_SALE"],
             "FROM_AUTO_SALE": r["AUTO_SALE"], "FROM_EXCESS_NO_SALE": max(min(stk + pipe - mbq, stk), 0),
             "FROM_EXCESS": r["EXCESS"], "STOCK_VALUE": r["VALUE_TO_RDC"], "TO_TYPE": "RDC",
             "SZ": r["SZ"], "FROM_SZ_CONT": r["SZ_CONT"], "FROM_SZ_STOCK": r["SZ_STOCK"], "FROM_SZ_PIPE": r["SZ_PIPE"],
             "FROM_SZ_KEEP": r["SZ_KEEP"], "FROM_SZ_EXCESS": r["EXCESS"] if r["SZ"] else None}
        out.append([d.get(c) for c in OUT_COLS])
    return out


def _rdc_filtered(args) -> list:
    want = {col: {v.strip().split(" ")[0].upper() if k == "from" else v.strip().upper()
                  for v in args.get(k, "").split(",") if v.strip()} for k, col in RDC_FILTERS.items()}
    return [r for r in load_rdc() if all(not s or str(r[c] or "").upper() in s for c, s in want.items())]


def rdc(args) -> dict:
    """To RDC tab: excess the short stores do not take, per store x major category, to the store's tagged RDC."""
    rows = _rdc_filtered(args)
    by = {}
    for r in rows:
        g = by.setdefault(r["RDC_CD"] or "NOT TAGGED", {"RDC_CD": r["RDC_CD"] or "NOT TAGGED", "STORES": set(), "LINES": 0,
                                                       "EXCESS": 0.0, "QTY_TO_STORES": 0.0, "QTY_TO_RDC": 0.0, "VALUE_TO_RDC": 0.0})
        g["STORES"].add(r["ST_CD"])
        g["LINES"] += 1
        for k in ("EXCESS", "QTY_TO_STORES", "QTY_TO_RDC", "VALUE_TO_RDC"):
            g[k] += r[k] or 0
    summ = sorted(({**g, "STORES": len(g["STORES"])} for g in by.values()), key=lambda g: -g["QTY_TO_RDC"])
    return {"rows": rows[:ART_MAX], "total": len(rows), "by_rdc": summ,
            "qty": sum(r["QTY_TO_RDC"] for r in rows), "value": sum(r["VALUE_TO_RDC"] or 0 for r in rows),
            "excess": sum(r["EXCESS"] for r in rows), "to_stores": sum(r["QTY_TO_STORES"] for r in rows),
            "stores": len({r["ST_CD"] for r in rows})}


# ---------------------------------------------------------------- leftover to RDC -> UPC stores (user 17-11-2026)
UPC_TABLE = "V2RETAIL.PULSE.IST_RDC_TO_UPC"   # built by INTER STORE TRANSFER/automation/ist_rdc_to_upc.py
UPC_COLS = ["AS_OF_DT", "PASS", "FROM_ST_CD", "FROM_ST_NM", "FROM_ZONE", "FROM_REGION", "FROM_RDC", "TO_ST_CD", "TO_ST_NM",
            "TO_ZONE", "TO_REGION", "TO_RDC", "TO_RDC_SOURCE", "TO_OPERATING", "SEG", "DIV", "SUB_DIV", "MAJ_CAT",
            "PLAN_SEASON", "SZ", "QTY", "VALUE", "FROM_QTY_TO_RDC", "TO_MBQ", "TO_SZ_CONT", "TO_STOCK", "TO_PIPELINE",
            "TO_IST_IN", "TO_NEED"]
UPC_FILTERS = {"size": "SZ", "from": "FROM_ST_CD", "to": "TO_ST_CD", "maj_cat": "MAJ_CAT", "seg": "SEG", "div": "DIV",
               "from_zone": "FROM_ZONE", "from_region": "FROM_REGION", "season": "PLAN_SEASON"}
_UPC = {"at": 0.0, "data": None}


def load_upc(force=False) -> list:
    with _LOCK:
        if not force and _UPC["data"] is not None and time.time() - _UPC["at"] < 600:
            return _UPC["data"]
        conn = data.connect()
        try:
            cur = conn.cursor()
            cur.execute(f"SELECT AS_OF_DT::varchar, {', '.join(UPC_COLS[1:])} FROM {UPC_TABLE} "
                        "ORDER BY TO_ST_CD, MAJ_CAT, SZ, QTY DESC")
            rows = [dict(zip(UPC_COLS, (_num(v) for v in r))) for r in cur.fetchall()]
        finally:
            conn.close()
        _UPC.update(at=time.time(), data=rows)
        return rows


def _upc_filtered(args) -> list:
    want = {col: {v.strip().split(" ")[0].upper() if k in ("from", "to") else v.strip().upper()
                  for v in args.get(k, "").split(",") if v.strip()} for k, col in UPC_FILTERS.items()}
    return [r for r in load_upc(force=args.get("refresh") == "1")
            if all(not s_ or str(r[c] or "").upper() in s_ for c, s_ in want.items())]


def upc(args) -> dict:
    """UPC stores tab: leftover-to-RDC stock allocated to UPC stores (same RDC first, then other RDC)."""
    rows = _upc_filtered(args)
    by = {}
    for r in rows:
        g = by.setdefault(r["TO_ST_CD"], {"TO_ST_CD": r["TO_ST_CD"], "TO_ST_NM": r["TO_ST_NM"], "TO_ZONE": r["TO_ZONE"],
                                          "TO_RDC": r["TO_RDC"], "TO_OPERATING": r["TO_OPERATING"], "FROM": set(),
                                          "CATS": set(), "QTY": 0.0, "SAME": 0.0, "VALUE": 0.0, "LINES": 0})
        g["FROM"].add(r["FROM_ST_CD"])
        g["CATS"].add(r["MAJ_CAT"])
        g["QTY"] += r["QTY"] or 0
        g["SAME"] += (r["QTY"] or 0) if str(r["PASS"]).startswith("1") else 0
        g["VALUE"] += r["VALUE"] or 0
        g["LINES"] += 1
    stores = sorted(({**g, "FROM": len(g["FROM"]), "CATS": len(g["CATS"])} for g in by.values()), key=lambda g: -g["QTY"])
    rd = {}
    for r in rows:
        k = (r["FROM_RDC"] or "NOT TAGGED", r["TO_RDC"] or "NOT TAGGED")
        g = rd.setdefault(k, {"FROM_RDC": k[0], "TO_RDC": k[1], "QTY": 0.0, "VALUE": 0.0, "TO": set(), "FROM": set()})
        g["QTY"] += r["QTY"] or 0
        g["VALUE"] += r["VALUE"] or 0
        g["TO"].add(r["TO_ST_CD"])
        g["FROM"].add(r["FROM_ST_CD"])
    rdcs = sorted(({**g, "TO": len(g["TO"]), "FROM": len(g["FROM"])} for g in rd.values()), key=lambda g: -g["QTY"])
    to_rdc = sum(r["QTY_TO_RDC"] or 0 for r in _rdc_filtered({k: v for k, v in args.items() if k != "to"}))
    qty = sum(r["QTY"] or 0 for r in rows)
    return {"rows": rows[:ART_MAX], "total": len(rows), "stores": stores, "rdcs": rdcs, "qty": qty,
            "value": sum(r["VALUE"] or 0 for r in rows), "same": sum(g["SAME"] for g in stores), "to_rdc": to_rdc,
            "upc_stores": len(stores), "from_stores": len({r["FROM_ST_CD"] for r in rows}),
            "as_of": str(rows[0]["AS_OF_DT"]) if rows else ""}


UPC_X = [("PASS", "PASS"), ("FROM STORE", "FROM_ST_CD"), ("FROM STORE NAME", "FROM_ST_NM"), ("FROM ZONE", "FROM_ZONE"),
         ("FROM REGION", "FROM_REGION"), ("FROM RDC", "FROM_RDC"), ("TO UPC STORE", "TO_ST_CD"), ("TO STORE NAME", "TO_ST_NM"),
         ("TO ZONE", "TO_ZONE"), ("TO REGION", "TO_REGION"), ("TO RDC", "TO_RDC"), ("TO RDC TAG SOURCE", "TO_RDC_SOURCE"),
         ("UPC STORE SELLING (LAST 7D)", "TO_OPERATING"), ("SEG", "SEG"), ("DIV", "DIV"), ("SUB DIV", "SUB_DIV"),
         ("MAJ CAT", "MAJ_CAT"), ("SEASON", "PLAN_SEASON"), ("SIZE", "SZ"), ("QTY TO UPC", "QTY"), ("VALUE", "VALUE"),
         ("FROM STORE QTY TO RDC", "FROM_QTY_TO_RDC"), ("UPC MBQ", "TO_MBQ"), ("UPC SIZE CONT", "TO_SZ_CONT"),
         ("UPC STOCK", "TO_STOCK"), ("UPC PIPELINE", "TO_PIPELINE"), ("UPC NORMAL IST IN", "TO_IST_IN"),
         ("UPC NEED BEFORE THIS LINE", "TO_NEED")]


def export_upc_xlsx(args):
    import xlsxwriter
    rows = _upc_filtered(args)
    d = upc(args)
    buf = io.BytesIO()
    wb = xlsxwriter.Workbook(buf, {"in_memory": True})
    hf = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#1F3A5F", "text_wrap": True, "valign": "top"})

    def sheet(name, head, data):
        ws = wb.add_worksheet(name)
        ws.write_row(0, 0, head, hf)
        for i, row in enumerate(data, 1):
            for k, v in enumerate(row):
                if v is None or v == "":
                    continue
                if isinstance(v, (int, float)):
                    ws.write_number(i, k, v)
                else:
                    ws.write_string(i, k, str(v))
        ws.set_column(0, len(head) - 1, 14)
        ws.freeze_panes(1, 0)
        ws.autofilter(0, 0, max(len(data), 1), len(head) - 1)

    sheet("TO UPC LINES", [h for h, _ in UPC_X], [[r[k] for _, k in UPC_X] for r in rows])
    sheet("BY UPC STORE", ["UPC STORE", "STORE NAME", "ZONE", "RDC", "SELLING (LAST 7D)", "FROM STORES", "MAJ CATS",
                           "QTY TO UPC", "OF WHICH SAME RDC", "VALUE", "LINES"],
          [[g["TO_ST_CD"], g["TO_ST_NM"], g["TO_ZONE"], g["TO_RDC"], g["TO_OPERATING"], g["FROM"], g["CATS"],
            g["QTY"], g["SAME"], round(g["VALUE"], 2), g["LINES"]] for g in d["stores"]])
    sheet("RDC TO RDC", ["FROM RDC (sending store)", "TO RDC (UPC store)", "QTY", "VALUE", "SENDING STORES", "UPC STORES"],
          [[g["FROM_RDC"], g["TO_RDC"], g["QTY"], round(g["VALUE"], 2), g["FROM"], g["TO"]] for g in d["rdcs"]])
    sheet("SUMMARY", ["ITEM", "VALUE"],
          [["Leftover to RDC (filters applied)", d["to_rdc"]], ["Allocated to UPC stores", d["qty"]],
           ["of which same RDC", d["same"]], ["Still to RDC", d["to_rdc"] - d["qty"]], ["Value to UPC", round(d["value"], 2)],
           ["UPC stores", d["upc_stores"]], ["Sending stores", d["from_stores"]], ["As of", d["as_of"]],
           ["Rule", "UPC store = store master status UPC. Need = MBQ - stock - pipeline - normal IST in (size: cont x MBQ). "
                    "Pass 1 same RDC, pass 2 other RDC, biggest leftover / need first, min 4 pc."]])
    wb.close()
    return buf.getvalue(), f"IST_RDC_TO_UPC_{time.strftime('%Y%m%d_%H%M')}.xlsx"


TR_COLS = [("STORE", "ST_CD"), ("STORE NAME", "ST_NM"), ("ZONE", "ZONE"), ("REGION", "REGION"), ("SEG", "SEG"),
           ("DIV", "DIV"), ("SUB DIV", "SUB_DIV"), ("MAJ CAT", "MAJ_CAT"), ("SEASON", "PLAN_SEASON"), ("SIZE", "SZ"),
           ("SIZE CONT", "SZ_CONT"), ("SIZE STOCK", "SZ_STOCK"), ("SIZE PIPELINE", "SZ_PIPE"),
           ("SIZE KEEP = CONT x (MBQ + SALE KEPT)", "SZ_KEEP"),
           ("STOCK (0001+0002)", "STOCK"), ("0001", "STOCK_0001"), ("0002", "STOCK_0002"), ("PIPELINE", "PIPELINE"),
           ("MBQ", "MBQ"), ("BUDGET SALE PLAN", "BGT_SALE"), ("AUTO SALE PLAN", "AUTO_SALE"),
           ("MAX SALE PLAN", "MAX_SALE"), ("LEVERAGE", "SALE_LEV"), ("SALE PLAN KEPT (MAX x LEVERAGE)", "SALE_KEPT"), ("ACTUAL SALE LAST 30D", "SALE_L30D"), ("TOTAL STORE EXCESS INCL. PIPELINE", "EXCESS_TOTAL"),
           ("EXCESS IN STORE (PICKABLE)", "EXCESS"),
           ("QTY TO SHORT STORES", "QTY_TO_STORES"), ("QTY TO RDC", "QTY_TO_RDC"), ("RDC", "RDC_CD"),
           ("RDC TAG SOURCE", "RDC_SOURCE"), ("VALUE TO RDC", "VALUE_TO_RDC")]


def _size_by(args) -> dict:
    pid = args.get("plan")
    if not pid or pid == "daily":
        return load_size(force=args.get("refresh") == "1")
    p = _plan(pid)
    if "sz_by" not in p:
        by = {}
        for s in ist_grid.size_rows(p["result"]):
            by.setdefault(s["NEAREST_RANK"], []).append(s)
        p["sz_by"] = by
    return p["sz_by"]


def sizes(args) -> dict:
    """Line x size rows of the transfer lines matching the page filters (rank= limits to one line)."""
    by = _size_by(args)
    if args.get("rank"):
        ranks = [int(x) for x in args["rank"].split(",") if x.strip().isdigit()]
    else:
        ranks = [int(r["NEAREST_RANK"]) for r in _filtered(args)]
    rows = [s for k in ranks for s in by.get(k, [])]
    return {"rows": rows[:ART_MAX], "total": len(rows), "qty": sum(s["QTY"] for s in rows), "lines": len(ranks)}


def _plan_art(pid):
    """Grid plan articles by line rank (None for the daily list)."""
    if not pid or pid == "daily":
        return None
    p = _plan(pid)
    if "by" not in p:
        by = {}
        for a in p["result"]["arts"]:
            by.setdefault(a["NEAREST_RANK"], []).append(a)
        p["by"] = by
    return p["by"]


def articles(args) -> dict:
    """Article rows of the transfer lines matching the page filters (rank= limits to one line)."""
    by = _plan_art(args.get("plan"))
    if by is None:
        by = load_art(force=args.get("refresh") == "1")
    if args.get("rank"):
        ranks = [int(x) for x in args["rank"].split(",") if x.strip().isdigit()]
    else:
        ranks = [int(r["NEAREST_RANK"]) for r in _filtered(args)]
    rows = [a for k in ranks for a in by.get(k, [])]
    return {"rows": rows[:ART_MAX], "total": len(rows), "qty": sum(a["QTY"] for a in rows),
            "articles": len({a["ARTICLE"] for a in rows}), "lines": len(ranks),
            "stock_dt": next((a["STOCK_DT"] for a in rows if a["STOCK_DT"]), None)}


def _filtered(args) -> list[dict]:
    d = load(plan=args.get("plan"))
    idx = {c: i for i, c in enumerate(d["cols"])}
    want = {col: {v.strip().upper() for v in args.get(key, "").split(",") if v.strip()}
            for key, col in FILTERS.items()}
    out = []
    for r in d["rows"]:
        if all(not vals or str(r[idx[col]] or "").upper() in vals for col, vals in want.items()):
            out.append(dict(zip(d["cols"], r)))
    return out


def _majcat_lines(lines):
    """Transfer list at major-category level: size lines of one from store x to store / RDC x major category summed."""
    pick = {}
    for r in lines:   # pickable excess of the sending store x category (size level = sum of the size excess)
        k = (r["FROM_ST_CD"], r["MAJ_CAT"])
        if r.get("SZ") and r.get("FROM_SZ_EXCESS") is not None:
            pick.setdefault(k, {})[r["SZ"]] = r["FROM_SZ_EXCESS"]
    g = {}
    for r in lines:
        k = (r["FROM_ST_CD"], r["TO_ST_CD"], r.get("TO_TYPE"), r["MAJ_CAT"])
        a = g.get(k)
        if a is None:
            a = g[k] = {c: r.get(c) for _, c in MC_COLS}
            a.update(QTY=0, STOCK_VALUE=0.0, EXTRA_SALE_30D=0.0, SIZE_LINES=0, _sz=[],
                     LEVEL="SIZE" if r.get("SZ") else "MAJ CAT")
            szx = pick.get((r["FROM_ST_CD"], r["MAJ_CAT"]))
            if szx:
                a["FROM_EXCESS"] = round(sum(v or 0 for v in szx.values()))
        a["QTY"] += r["QTY"] or 0
        a["STOCK_VALUE"] += r.get("STOCK_VALUE") or 0
        a["EXTRA_SALE_30D"] += r.get("EXTRA_SALE_30D") or 0
        a["NEAREST_RANK"] = min(a["NEAREST_RANK"], r["NEAREST_RANK"])
        if r.get("SZ"):
            a["SIZE_LINES"] += 1
            a["_sz"].append(f"{r['SZ']} {r['QTY']:.0f}")
    for a in g.values():
        a["SIZES"] = ", ".join(a.pop("_sz"))
        a["STOCK_VALUE"] = round(a["STOCK_VALUE"], 2)
    return sorted(g.values(), key=lambda a: a["NEAREST_RANK"])


def _donors(lines):
    g = {}
    for r in lines:
        k = (r["FROM_ST_CD"], r["MAJ_CAT"])
        a = g.setdefault(k, {**{c: r[c] for c in ("FROM_ST_CD", "FROM_ST_NM", "FROM_ZONE", "FROM_REGION", "SEG", "DIV",
                                                 "SUB_DIV", "MAJ_CAT", "SEASON", "FROM_STOCK", "FROM_STOCK_0001", "FROM_STOCK_0002",
                                                 "FROM_PIPELINE", "FROM_MBQ", "FROM_SALE_30D", "FROM_BGT_SALE", "FROM_AUTO_SALE",
                                                 "FROM_EXCESS_NO_SALE", "FROM_EXCESS_TOTAL", "FROM_EXCESS", "FROM_MAX_SALE", "FROM_SALE_LEV")}, "QTY_OUT": 0, "QTY_TO_STORES": 0,
                                                 "QTY_TO_RDC": 0, "STOCK_VALUE": 0, "TO": []})
        if r.get("SZ") and r.get("FROM_SZ_EXCESS") is not None:   # size-level category: pickable = sum of size excess (14-11)
            a.setdefault("_SZX", {})[r["SZ"]] = r["FROM_SZ_EXCESS"]
        a["QTY_OUT"] += r["QTY"]
        a["QTY_TO_RDC" if r.get("TO_TYPE") == "RDC" else "QTY_TO_STORES"] += r["QTY"]
        a["STOCK_VALUE"] += r["STOCK_VALUE"] or 0
        if r.get("TO_TYPE") == "RDC":
            a["TO"].append((1e9, f"{r['TO_ST_CD']} ({r['QTY']:.0f} pc, RDC)"))
        else:
            a["TO"].append((r["KM"], f"{r['TO_ST_CD']} ({r['QTY']:.0f} pc, {r['KM']} km)"))
    for a in g.values():
        szx = a.pop("_SZX", None)
        if szx:
            a["FROM_EXCESS"] = round(sum(szx.values()))
        a["EXCESS_LEFT"] = (a["FROM_EXCESS"] or 0) - a["QTY_OUT"]
        a["RECEIVER_STORES"] = sum(1 for k_, _ in a["TO"] if k_ != 1e9)
        a["RECEIVERS"] = ", ".join(t for _, t in sorted(a.pop("TO")))
    return sorted(g.values(), key=lambda a: -a["QTY_OUT"])


def _receivers(lines):
    g = {}
    for r in lines:
        if r.get("TO_TYPE") == "RDC":   # RDC lines are not short stores
            continue
        k = (r["TO_ST_CD"], r["MAJ_CAT"])
        a = g.setdefault(k, {**{c: r.get(c) for c in ("TO_ST_CD", "TO_ST_NM", "TO_ZONE", "TO_REGION", "TO_HUB",
                                                 "TO_HUB_NAME", "SEG", "DIV",
                                                 "SUB_DIV", "MAJ_CAT", "SEASON", "TO_STOCK", "TO_STOCK_0001", "TO_STOCK_0002",
                                                 "TO_PIPELINE", "TO_PIPE_INTRANSIT",
                                                 "TO_PIPE_RDC_PRD", "TO_PIPE_HUB_PRD", "TO_PIPE_PTL", "TO_MBQ",
                                                 "TO_SHORT", "TO_ALC_DAYS", "TO_SALE_PD", "TO_ALC_MBQ", "TO_ALC_SHORT")}, "QTY_IN": 0, "EXTRA_SALE_30D": 0, "FROM": []})
        a["QTY_IN"] += r["QTY"]
        a["EXTRA_SALE_30D"] += r["EXTRA_SALE_30D"] or 0
        a["FROM"].append((r["KM"], f"{r['FROM_ST_CD']} ({r['QTY']:.0f} pc, {r['KM']} km)"))
    for a in g.values():
        a["SHORT_LEFT"] = (a["TO_SHORT"] or 0) - a["QTY_IN"]
        a["DONOR_STORES"] = len(a["FROM"])
        a["DONORS"] = ", ".join(t for _, t in sorted(a.pop("FROM")))
    return sorted(g.values(), key=lambda a: -a["QTY_IN"])


def _sheet(wb, title, rows, cols):
    """Write-only sheet (14-11-2026: fast for 1.5 lakh rows): styled header, widths, frozen header, filter."""
    from openpyxl.cell import WriteOnlyCell
    ws = wb.create_sheet(title)
    for i, (h, _) in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(i)].width = min(max(len(h) + 2, 9), 40)
    ws.freeze_panes = "A2"
    head = PatternFill("solid", fgColor="1F3A5F")
    hdr = []
    for h, _ in cols:
        c = WriteOnlyCell(ws, value=h)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = head
        c.alignment = Alignment(vertical="center", wrap_text=True)
        hdr.append(c)
    ws.append(hdr)
    n = 0
    for r in rows:
        ws.append([season(r.get("MAJ_CAT")) if k == "SEASON" and r.get(k) is None else r.get(k) for _, k in cols])
        n += 1
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{n + 1}"


def _notes_sheet(wb):
    """NOTES sheet of a write-only workbook: first appended row is the bold title."""
    ws = wb.create_sheet("NOTES")
    ws.column_dimensions["A"].width = 18
    ws.column_dimensions["B"].width = 95
    return ws


def _note(ws, line):
    from openpyxl.cell import WriteOnlyCell
    if not getattr(ws, "_titled", False) and line:
        c = WriteOnlyCell(ws, value=line[0])
        c.font = Font(bold=True, size=13)
        ws.append([c] + list(line[1:]))
        ws._titled = True
    else:
        ws.append(line)


def _rdc_size_rows(lines):
    """RDC lines as size rows (they have no article split): size = the line's size, blank = category level."""
    out = []
    for r in lines:
        if r.get("TO_TYPE") != "RDC":
            continue
        hv = None if r.get("FROM_SZ_STOCK") is None else (r.get("FROM_SZ_STOCK") or 0) + (r.get("FROM_SZ_PIPE") or 0)
        out.append({"NEAREST_RANK": r["NEAREST_RANK"], "FROM_ST_CD": r["FROM_ST_CD"], "TO_ST_CD": r["TO_ST_CD"],
                    "TO_TYPE": "RDC", "TO_HUB": None, "MAJ_CAT": r["MAJ_CAT"], "SEASON": r.get("SEASON"), "KM": None,
                    "SZ": r.get("SZ") or "CATEGORY LEVEL", "QTY": r["QTY"], "ARTICLES": None, "VALUE": r.get("STOCK_VALUE"),
                    "FROM_SZ_HAVE": hv, "FROM_SZ_KEEP": r.get("FROM_SZ_KEEP"), "FROM_SZ_SPARE": r.get("FROM_SZ_EXCESS")})
    return out


T_COLS = [("NEAREST RANK", "NEAREST_RANK"), ("FROM STORE", "FROM_ST_CD"), ("FROM STORE NAME", "FROM_ST_NM"),
          ("FROM ZONE", "FROM_ZONE"), ("FROM REGION", "FROM_REGION"), ("TO STORE", "TO_ST_CD"),
          ("TO STORE NAME", "TO_ST_NM"), ("TO ZONE", "TO_ZONE"), ("TO REGION", "TO_REGION"), ("TO HUB", "TO_HUB"),
          ("TO HUB NAME", "TO_HUB_NAME"), ("TO TYPE", "TO_TYPE"), ("SEG", "SEG"),
          ("DIV", "DIV"), ("SUB DIV", "SUB_DIV"), ("MAJ CAT", "MAJ_CAT"), ("SEASON", "SEASON"), ("SIZE", "SZ"),
          ("KM", "KM"), ("KM BAND", "KM_BAND"),
          ("TRANSFER QTY", "QTY"), ("FROM STOCK", "FROM_STOCK"), ("FROM 0001", "FROM_STOCK_0001"),
          ("FROM 0002", "FROM_STOCK_0002"),
          ("FROM PIPELINE", "FROM_PIPELINE"), ("FROM MBQ", "FROM_MBQ"), ("FROM BUDGET SALE PLAN", "FROM_BGT_SALE"),
          ("FROM AUTO SALE PLAN", "FROM_AUTO_SALE"), ("FROM MAX SALE PLAN", "FROM_MAX_SALE"),
          ("FROM LEVERAGE", "FROM_SALE_LEV"), ("FROM SALE PLAN KEPT (MAX x LEVERAGE)", "FROM_SALE_30D"),
          ("FROM EXCESS WITHOUT SALE PLAN", "FROM_EXCESS_NO_SALE"), ("FROM TOTAL STORE EXCESS INCL. PIPELINE", "FROM_EXCESS_TOTAL"),
          ("FROM EXCESS IN STORE (PICKABLE)", "FROM_EXCESS"),
          ("TO STOCK", "TO_STOCK"), ("TO 0001", "TO_STOCK_0001"), ("TO 0002", "TO_STOCK_0002"), ("TO PIPELINE", "TO_PIPELINE"),
          ("TO IN TRANSIT", "TO_PIPE_INTRANSIT"), ("TO RDC PENDING", "TO_PIPE_RDC_PRD"),
          ("TO HUB PENDING", "TO_PIPE_HUB_PRD"), ("TO PTL", "TO_PIPE_PTL"), ("TO MBQ", "TO_MBQ"),
          ("TO SHORT", "TO_SHORT"), ("FROM SIZE CONT", "FROM_SZ_CONT"), ("FROM SIZE STOCK", "FROM_SZ_STOCK"),
          ("FROM SIZE PIPELINE", "FROM_SZ_PIPE"), ("FROM SIZE KEEP = CONT x (MBQ + SALE KEPT)", "FROM_SZ_KEEP"),
          ("FROM SIZE EXCESS (PICKABLE)", "FROM_SZ_EXCESS"), ("TO SIZE CONT", "TO_SZ_CONT"), ("TO SIZE STOCK", "TO_SZ_STOCK"),
          ("TO SIZE PIPELINE", "TO_SZ_PIPE"), ("TO SIZE MBQ = CONT x MBQ", "TO_SZ_MBQ"), ("TO SIZE SHORT", "TO_SZ_SHORT"),
          ("TO ALC DAYS", "TO_ALC_DAYS"), ("TO SALE PER DAY", "TO_SALE_PD"),
          ("TO ALC MBQ (MBQ + (ALC DAYS + 7) x SALE/DAY)", "TO_ALC_MBQ"), ("TO ALLOCATION SHORT", "TO_ALC_SHORT"),
          ("STOCK VALUE", "STOCK_VALUE"), ("EXTRA SALE 30D", "EXTRA_SALE_30D")]
_MC_SKIP = {"SZ", "FROM_SZ_CONT", "FROM_SZ_STOCK", "FROM_SZ_PIPE", "FROM_SZ_KEEP", "FROM_SZ_EXCESS", "TO_SZ_CONT",
            "TO_SZ_STOCK", "TO_SZ_PIPE", "TO_SZ_MBQ", "TO_SZ_SHORT"}
MC_COLS = ([c for c in T_COLS if c[1] not in _MC_SKIP and c[1] != "QTY"][:19]   # up to KM BAND
           + [("LEVEL (SIZE / MAJ CAT)", "LEVEL"), ("TRANSFER QTY", "QTY"), ("SIZE LINES", "SIZE_LINES"), ("SIZES (QTY)", "SIZES")]
           + [c for c in T_COLS if c[1] not in _MC_SKIP and c[1] != "QTY"][19:])
D_COLS = [("FROM STORE", "FROM_ST_CD"), ("FROM STORE NAME", "FROM_ST_NM"), ("ZONE", "FROM_ZONE"),
          ("REGION", "FROM_REGION"), ("SEG", "SEG"), ("DIV", "DIV"), ("SUB DIV", "SUB_DIV"), ("MAJ CAT", "MAJ_CAT"), ("SEASON", "SEASON"),
          ("STOCK", "FROM_STOCK"), ("0001", "FROM_STOCK_0001"), ("0002", "FROM_STOCK_0002"), ("PIPELINE", "FROM_PIPELINE"), ("MBQ", "FROM_MBQ"),
          ("BUDGET SALE PLAN", "FROM_BGT_SALE"), ("AUTO SALE PLAN", "FROM_AUTO_SALE"), ("MAX SALE PLAN", "FROM_MAX_SALE"),
          ("LEVERAGE", "FROM_SALE_LEV"), ("SALE PLAN KEPT (MAX x LEVERAGE)", "FROM_SALE_30D"),
          ("EXCESS WITHOUT SALE PLAN", "FROM_EXCESS_NO_SALE"), ("TOTAL STORE EXCESS INCL. PIPELINE", "FROM_EXCESS_TOTAL"), ("EXCESS IN STORE (PICKABLE)", "FROM_EXCESS"),
          ("QTY OUT", "QTY_OUT"), ("QTY TO SHORT STORES", "QTY_TO_STORES"),
          ("QTY TO RDC", "QTY_TO_RDC"),
          ("EXCESS LEFT", "EXCESS_LEFT"), ("RECEIVER STORES", "RECEIVER_STORES"), ("RECEIVERS", "RECEIVERS"),
          ("STOCK VALUE", "STOCK_VALUE")]
A_COLS = [("NEAREST RANK", "NEAREST_RANK"), ("FROM STORE", "FROM_ST_CD"), ("TO STORE", "TO_ST_CD"),
          ("MAJ CAT", "MAJ_CAT"), ("SEASON", "SEASON"), ("KM", "KM"), ("LINE QTY", "LINE_QTY"), ("PICK SEQ", "PICK_SEQ"),
          ("GEN ARTICLE", "GEN_ART"), ("ARTICLE", "ARTICLE"), ("ARTICLE DESC", "ARTICLE_DESC"), ("COLOR", "COLOR"),
          ("SIZE", "SIZE"), ("TRANSFER QTY", "QTY"), ("VALUE", "VALUE"), ("FROM ARTICLE STOCK", "FROM_ART_STOCK"),
          ("FROM 0001", "FROM_ART_0001"), ("FROM 0002", "FROM_ART_0002"), ("FROM GEN ART STOCK", "FROM_GENART_STOCK"),
          ("FROM GEN ART SALE 30D", "FROM_GENART_SALE_L30D"), ("TO GEN ART STOCK", "TO_GENART_STOCK"),
          ("TO GEN ART SALE 30D", "TO_GENART_SALE_L30D"), ("PICK RULE", "PICK_RULE")]
S_COLS = [("NEAREST RANK", "NEAREST_RANK"), ("FROM STORE", "FROM_ST_CD"), ("TO STORE", "TO_ST_CD"), ("TO TYPE", "TO_TYPE"), ("TO HUB", "TO_HUB"),
          ("MAJ CAT", "MAJ_CAT"), ("SEASON", "SEASON"), ("KM", "KM"), ("SIZE", "SZ"), ("TRANSFER QTY", "QTY"), ("ARTICLES", "ARTICLES"),
          ("VALUE", "VALUE"), ("TO SIZE CONT", "TO_SZ_CONT"), ("TO SIZE TARGET (MBQ x CONT)", "TO_SZ_TARGET"),
          ("TO SIZE STOCK + PIPELINE", "TO_SZ_HAVE"), ("TO SIZE NEED", "TO_SZ_NEED"),
          ("FROM SIZE STOCK + PIPELINE", "FROM_SZ_HAVE"), ("FROM SIZE KEEP ((MBQ + 30D SALE) x CONT)", "FROM_SZ_KEEP"),
          ("FROM SIZE SPARE", "FROM_SZ_SPARE")]
R_COLS = [("TO STORE", "TO_ST_CD"), ("TO STORE NAME", "TO_ST_NM"), ("ZONE", "TO_ZONE"), ("REGION", "TO_REGION"),
          ("HUB", "TO_HUB"), ("HUB NAME", "TO_HUB_NAME"),
          ("SEG", "SEG"), ("DIV", "DIV"), ("SUB DIV", "SUB_DIV"), ("MAJ CAT", "MAJ_CAT"), ("SEASON", "SEASON"), ("STOCK", "TO_STOCK"),
          ("0001", "TO_STOCK_0001"), ("0002", "TO_STOCK_0002"),
          ("PIPELINE", "TO_PIPELINE"), ("IN TRANSIT", "TO_PIPE_INTRANSIT"), ("RDC PENDING", "TO_PIPE_RDC_PRD"),
          ("HUB PENDING", "TO_PIPE_HUB_PRD"), ("PTL", "TO_PIPE_PTL"), ("MBQ", "TO_MBQ"), ("SHORT", "TO_SHORT"),
          ("ALC DAYS", "TO_ALC_DAYS"), ("SALE PER DAY", "TO_SALE_PD"), ("ALC MBQ (MBQ + (ALC DAYS + 7) x SALE/DAY)", "TO_ALC_MBQ"),
          ("ALLOCATION SHORT", "TO_ALC_SHORT"),
          ("QTY IN", "QTY_IN"), ("SHORT LEFT", "SHORT_LEFT"), ("DONOR STORES", "DONOR_STORES"), ("DONORS", "DONORS"),
          ("EXTRA SALE 30D", "EXTRA_SALE_30D")]


def export_sizes_xlsx(args) -> tuple[bytes, str]:
    """Maj cat x size download (user 23-10-2026): summary pivot + line x size list for the page filters."""
    lines = _filtered(args)
    d = load(plan=args.get("plan"))
    by = _size_by(args)
    rows = [dict(s, TO_TYPE="STORE") for r in lines if r.get("TO_TYPE") != "RDC"
            for s in by.get(int(r["NEAREST_RANK"]), [])] + _rdc_size_rows(lines)
    piv = {}
    for s in rows:
        k = (s["MAJ_CAT"], s["SZ"])
        p = piv.setdefault(k, {"MAJ_CAT": k[0], "SZ": k[1], "QTY": 0, "QTY_TO_STORES": 0, "QTY_TO_RDC": 0, "VALUE": 0.0,
                               "LINES": set(), "FROM": set(), "TO": set()})
        p["QTY"] += s["QTY"]
        p["QTY_TO_RDC" if s["TO_TYPE"] == "RDC" else "QTY_TO_STORES"] += s["QTY"]
        p["VALUE"] += s["VALUE"] or 0
        p["LINES"].add(s["NEAREST_RANK"]); p["FROM"].add(s["FROM_ST_CD"]); p["TO"].add(s["TO_ST_CD"])
    summ = [{**{k: v for k, v in p.items() if k not in ("LINES", "FROM", "TO")}, "VALUE": round(p["VALUE"], 2),
             "LINES": len(p["LINES"]), "FROM_STORES": len(p["FROM"]), "TO_STORES": len(p["TO"])}
            for p in sorted(piv.values(), key=lambda p: (p["MAJ_CAT"], -p["QTY"]))]
    wb = Workbook(write_only=True)
    ws = _notes_sheet(wb)
    used = [f"{k} = {args.get(k)}" for k in FILTERS if args.get(k)]
    for line in [["INTER STORE TRANSFER - major category x size"], ["Data", d["refreshed"]],
                 ["Downloaded", f"{dt.datetime.now():%d-%m-%Y %H:%M}"], ["Filters", "; ".join(used) or "none (all stores)"],
                 ["Lines", len(lines)], ["Size rows", len(rows)], ["Transfer qty", sum(s["QTY"] for s in rows)], [],
                 ["Size target", "Receiving store: MBQ x budget size contribution (BUDGET_CONT_ST_MAJ_SZ_CONT_MENS_LADIES_GM / _KIDS)"],
                 ["Size need", "Receiving store: size target - size stock - size pipeline (before this plan)"],
                 ["Size keep / spare", "Sending store: keep = (MBQ + 30D sale) x contribution; spare = size stock + pipeline - keep"],
                 ["NO SIZE", "Article without a size - only the category check applies"]]:
        _note(ws, line)
    _sheet(wb, "MAJ CAT x SIZE", summ, [("MAJ CAT", "MAJ_CAT"), ("SEASON", "SEASON"), ("SIZE", "SZ"), ("TRANSFER QTY", "QTY"),
                                        ("QTY TO SHORT STORES", "QTY_TO_STORES"), ("QTY TO RDC", "QTY_TO_RDC"), ("VALUE", "VALUE"),
                                        ("LINES", "LINES"), ("FROM STORES", "FROM_STORES"), ("TO STORES", "TO_STORES")])
    _sheet(wb, "SIZE LIST", rows, S_COLS)
    buf = io.BytesIO()
    wb.save(buf)
    tag = "-".join(args.get(k).replace(",", "+") for k in ("from", "to", "maj_cat", "to_hub") if args.get(k)) or "ALL"
    return buf.getvalue(), f"IST_MAJCAT_SIZE_{tag}_{dt.datetime.now():%Y%m%d_%H%M}.xlsx"


def export_xlsx(args) -> tuple[bytes, str]:
    lines = _filtered(args)
    d = load(plan=args.get("plan"))
    gp = ist_grid.get(args["plan"]) if args.get("plan") and args["plan"] != "daily" else None
    wb = Workbook(write_only=True)
    ws = _notes_sheet(wb)
    used = [f"{k} = {args.get(k)}" for k in FILTERS if args.get(k)]
    for line in ([["INTER STORE TRANSFER - excess store to nearest short store, by major category"],
                 ["Data", d["refreshed"]], ["Downloaded", f"{dt.datetime.now():%d-%m-%Y %H:%M}"],
                 ["Filters", "; ".join(used) or "none (all stores)"],
                 ["Lines", len(lines)], ["Transfer qty", sum(r["QTY"] for r in lines)], [],
                 ["Rules"],
                 ["Stock", "SLoc 0001 + 0002 (0006 / 0017 not counted)"],
                 ["MBQ", "Budget display qty (BRONZE.BUDGET_SALE_BGT_A_DISP_RAM_SIR FINAL_AUTO_DISP_Q)"],
                 ["Sending store", "Excess = stock + its pipeline - MBQ - sale plan kept (keeps MBQ + sale plan, pipeline counted "
                                   "as its stock), never more than the stock in the store (0001 + 0002)"],
                 ["Leverage / W-PW", "W and PW season major categories only: sale plan kept = MAX sale plan x leverage (max <= 100 pc "
                                     "150%, > 100 - 200 pc 130%, > 200 pc 120%; same leverage on the grid auto plan) and the "
                                     "sending store's MBQ is taken as 0. Other seasons: no leverage, real MBQ (12-11-2026)"],
                 ["Sale plan kept", "MAX(budget sale plan, auto sale plan) per store x major category (12-11-2026). Budget = "
                                    "AKS_GOLD.GLD_MONTH_PLAN_DAY_WISE_LIVE (day-wise); auto = AKS_GOLD.VW_MTF_SALE_DISP_MAJ_CAT "
                                    "(monthly, prorated by days). Window from today by major category season: W till 31-Mar, "
                                    "PW till 28-Feb, other seasons next 30 days"],
                 ["Receiving store", "Operating store; short = MBQ - stock - pipeline (in transit, RDC/hub pending, PTL)"],
                 ["Pairing", "Same major category, any distance (no km limit); per sending store the short stores are grouped by their "
                                     "mapped hub (SAP ZWMHUB01), nearest hub first, and inside the hub the nearest store is "
                                     "filled completely first, then the next"],
                 ["Minimum", "4 pc per line"],
                 ["Size check (daily list)", "Budget size contribution (BUDGET_CONT_ST_MAJ_SZ_CONT_MENS_LADIES_GM / _KIDS, first month "
                                             "with data): a piece moves only within the receiving store's size need (MBQ x size "
                                             "contribution - size stock - size pipeline) and the sending store's size spare (size "
                                             "stock + pipeline - (MBQ + 30D sale) x contribution); no size row -> category check only"],
                 ["Hub", "Receiving store's hub from SAP ZWMHUB01 (BRONZE.ZWMHUB01)"],
                 ["Article list", "Each line split into the sending store's articles (SLoc 0001+0002 article stock); "
                                  "per sending store x category the nearest line picks first: 1) generic article not sold "
                                  "here in 30 days but sold at the receiving store, 2) not sold here, 3) slowest here; "
                                  "inside a rule the receiving store's best seller, then biggest stock; article sent whole "
                                  "unless the line needs less"],
                 ["To RDC (leftover)", "Per sending store x major category: excess - qty planned to short stores, min 4 pc, "
                                       "goes to the store's tagged RDC (SAP ZWMHUB01 RDC, else ARS tagged RDC). "
                                       "Daily list only (not a grid plan)"],
                 ["Size level (13-11-2026)", "A major category with budget size contribution is transferred per SIZE: sending "
                                             "store size excess = MIN(size stock + size pipeline - size cont x (MBQ + sale plan "
                                             "kept), size stock); receiving store size short = size cont x MBQ - size stock - "
                                             "size pipeline; size contribution 0 -> no IST for that size. Other categories: "
                                             "category level (SIZE blank). Leftover goes to RDC per size"],
                 ["ALC MBQ / allocation short", "Information only: ALC MBQ = MBQ + (allocation days + 7 leverage days) x sale per day; "
                                                "allocation days = Desktop ALC-MASTER Excel (store), sale per day = "
                                                "Desktop ALC-PER DAY SALE Excel (WERKS x MAJ_CAT SAL_PD); allocation short = "
                                                "ALC MBQ - stock - pipeline"],
                 ["TRANSFER LIST (MAJ CAT)", "Same plan as TRANSFER LIST, size lines summed to one line per from store x "
                                             "to store / RDC x major category (SIZES = size qty on the line)"],
                 ["Posting", "View only - raise the store-to-store transfer in SAP"]]
             + ([[], ["GRID PLAN", ist_grid.label(gp)],
                 ["Grid contribution", "GOLD.ARS_CONT_MASTER_SNAP (ARS master snapshot); CLR / FAB / M_VND_CD at company level (CO) "
                                       "for every store; size = budget size contribution "
                                       f"{gp['result']['sz_month']:%b-%Y} (BUDGET_CONT_ST_MAJ_SZ_CONT_MENS_LADIES_GM / _KIDS)"],
                 ["Grid rule", "An article moves only within the receiving store's need (MBQ x contribution - stock - pipeline of "
                               "that value) AND the sending store's spare (stock - (MBQ + 30D sale) x contribution) of every "
                               "chosen grid value it carries; no contribution row or no value on the article -> that grid not checked"],
                 ["Article pick (grid plan)", "Per sending store x category: generic article not sold here in 30 days first, "
                                              "then slowest (stock / 30-day sale), then biggest article stock"],
                 ["CATEGORY QTY", "Qty the line could take at category level only; TRANSFER QTY is what fits the grids"]]
                if gp else [])):
        _note(ws, line)
    _sheet(wb, "TRANSFER LIST", lines, T_COLS + ([("CATEGORY QTY", "CAT_QTY")] if gp else []))
    _sheet(wb, "TRANSFER LIST (MAJ CAT)", _majcat_lines(lines), MC_COLS)   # 14-11-2026 user
    by = _plan_art(args.get("plan"))
    if by is None:
        by = load_art()
    _sheet(wb, "ARTICLE LIST", [a for r in lines for a in by.get(int(r["NEAREST_RANK"]), [])],
           A_COLS + ([("GRID VALUES", "GRID_VALUES")] if gp else []))
    sby = _size_by(args)
    _sheet(wb, "SIZE LIST", [dict(s, TO_TYPE="STORE") for r in lines if r.get("TO_TYPE") != "RDC"
                             for s in sby.get(int(r["NEAREST_RANK"]), [])] + _rdc_size_rows(lines), S_COLS)
    _sheet(wb, "EXCESS STORES (SEND)", _donors(lines), D_COLS)
    _sheet(wb, "SHORT STORES (RECEIVE)", _receivers(lines), R_COLS)
    if not gp:   # leftover to RDC is built for the daily list only
        _sheet(wb, "TO RDC (LEFTOVER)", _rdc_filtered(args), TR_COLS)
    buf = io.BytesIO()
    wb.save(buf)
    tag = "-".join(args.get(k).replace(",", "+") for k in ("from", "to", "maj_cat") if args.get(k)) or "ALL"
    if gp:
        tag = "GRID_" + "+".join(gp["grids"] or ["CAT"]) + "_" + tag
    return buf.getvalue(), f"INTER_STORE_TRANSFER_{tag}_{dt.datetime.now():%Y%m%d_%H%M}.xlsx"
