"""Inter Store Transfer - GRID PLAN (user 22-10-2026): the user ticks one or more grids on /ist and a transfer plan is
built here at article level, where every piece must fit the chosen grids at both ends.
Inputs (rebuilt daily ~14:40 IST by Desktop\\INTER STORE TRANSFER\\automation\\ist_grid_prep.py):
  PULSE.IST_BGT_INPUT   store x major category: MBQ, stock, pipeline, 30-day plan sale, coordinates (same as daily IST)
  PULSE.IST_GRID_KEYS   store x major category taking part (S sender / R receiver; no km limit since 23-10-2026)
  PULSE.IST_GRID_POOL   sending store x article: stock + grid values
  PULSE.IST_GRID_NEED   store x category x grid value: contribution (ARS_CONT_MASTER_SNAP; size = budget size
                        contribution) and have qty (receiver stock + pipeline, sender stock)
Rules (same as the daily list, plus the grid check):
  category: sender excess = stock - MBQ - 30D plan sale; receiver short = MBQ - stock - pipeline; same category,
            any distance, min MIN_QTY pc a line. ORDER (user 23-10-2026): per sending store the receiving stores are
            grouped by their HUB (BRONZE.ZWMHUB01); nearest hub first (km to its nearest short store), and inside a hub
            the NEAREST store is filled completely first, then the second nearest and so on (user 24-10-2026; was the
            highest short first)
  grid value (each chosen grid): receiver need = MBQ x contribution - have; sender spare = stock -
            (MBQ + 30D sale) x contribution. An article moves only within the receiver's need AND the sender's spare of
            every chosen grid value it carries. No contribution row for that store x category x value, or no grid value on
            the article -> that grid is not checked for it.
  article pick (per sending store x category): generic article not sold at the sender in 30 days first, then slowest
            (generic stock / 30-day sale), then biggest article stock. View only - nothing is posted in SAP.
How it runs (24-10-2026: builds ran the portal PC out of memory once the inputs grew to ~1 crore rows):
  * every build is its own process (python ist_grid.py --build <id>), so the portal stays responsive and gets the
    memory back; one build at a time (lock file), the others wait
  * the prep tables are saved once per daily refresh in CACHE_DIR, one file per major category, and the plan is built
    one category at a time (categories never share stock or need, so the result is the same as one big run)
  * plans are kept in PLAN_DIR (<id>.json status + <id>.pkl result), so they survive a portal restart; the last
    KEEP_PLANS are kept, the last LOADED_MAX opened ones are held in portal memory"""
from __future__ import annotations

import collections
import datetime as dt
import glob
import hashlib
import json
import math
import os
import pickle
import shutil
import subprocess
import sys
import threading
import time
import uuid

import data

GRIDS = [("RNG_SEG", "Range segment (E / V / P / SP)"), ("MERGE_RNG_SEG", "Merged segment (EV / PSP)"),
         ("MERGE2_RNG_SEG", "Merged segment 2 (E / VP / SP)"), ("FIT", "Fit"), ("M_YARN_02", "Yarn"),
         ("WEAVE_2", "Weave / print"), ("CLR", "Colour (company level)"), ("FAB", "Fabric (company level)"),
         ("M_VND_CD", "Vendor (company level)"), ("SZ", "Size (budget size contribution)")]
GRID_KEYS = [g for g, _ in GRIDS]
MAX_KM = None      # no distance limit (user 23-10-2026, was 150)
MIN_QTY = 4        # user 23-10-2026 (was 10)
SLOCS = ("0001", "0002", "0006", "0017")   # columns carried; stock that counts = USE_SLOCS
USE_SLOCS = ("0001", "0002")
PIPES = ("INTRANSIT", "RDC_PRD", "HUB_PRD", "PTL")
SRC = "V2RETAIL.PULSE.IST_BGT_INPUT"
KEYS = "V2RETAIL.PULSE.IST_GRID_KEYS"
POOL = "V2RETAIL.PULSE.IST_GRID_POOL"
NEED = "V2RETAIL.PULSE.IST_GRID_NEED"
KEEP_PLANS = 12
LOADED_MAX = 2     # finished plans held in portal memory (the others are read from disk when opened)
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(HERE, "ist_grid_cache")
PLAN_DIR = os.path.join(HERE, "ist_grid_plans")
LOCK_FILE = os.path.join(PLAN_DIR, "build.lock")
CACHE_LOCK = os.path.join(PLAN_DIR, "cache.lock")   # one cache writer at a time (24-10-2026: the 14:50 task and a
                                                    # second process wrote the same folder at once -> broken cache)
BEAT_S = 15        # a running build writes its status at least this often
DEAD_S = 180       # ... and is shown as stopped when it has not done so for this long

_LOCK = threading.Lock()
_LOADED: "collections.OrderedDict[str, dict]" = collections.OrderedDict()


def _f(v):
    return float(v) if v is not None else 0.0


def _stamp(cur):
    return cur.execute(f"SELECT MAX(LAST_ALTERED)::VARCHAR FROM V2RETAIL.INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'PULSE'"
                       f" AND TABLE_NAME IN ('IST_GRID_POOL', 'IST_GRID_NEED', 'IST_GRID_KEYS')").fetchone()[0]


def current_stamp() -> str:
    conn = data.connect()
    try:
        return _stamp(conn.cursor())
    finally:
        conn.close()


# ---- input cache: one folder per daily refresh, one file per major category ----
def _cache_path(stamp):
    return os.path.join(CACHE_DIR, hashlib.md5(stamp.encode()).hexdigest()[:12])


def _dump(path, obj):
    with open(path + ".tmp", "wb") as fh:
        pickle.dump(obj, fh, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(path + ".tmp", path)


def _load(path):
    with open(path, "rb") as fh:
        return pickle.load(fh)


def _lock(path, wait_msg=None):
    """Exclusive lock on a file (released by closing the returned handle); waits while another process holds it."""
    import msvcrt
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fh = open(path, "a+")
    while True:
        try:
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            return fh
        except OSError:
            if wait_msg:
                wait_msg()
            time.sleep(5)


def _cache_ok(path):
    """Complete cache folder: meta written last and every category file it lists is there."""
    try:
        meta = _load(os.path.join(path, "meta.pkl"))
    except (OSError, EOFError, pickle.UnpicklingError):
        return False
    return bool(meta.get("files")) and all(os.path.exists(os.path.join(path, f)) for f in meta["files"])


def build_cache(msg=print) -> str:
    """Save the prep tables of the current daily refresh (skipped when already saved); returns the folder."""
    lock = _lock(CACHE_LOCK, lambda: msg("Waiting for the inputs being saved by another process…"))
    conn = data.connect()
    try:
        cur = conn.cursor()
        stamp = _stamp(cur)
        path = _cache_path(stamp)
        if _cache_ok(path):
            return path
        t0 = time.time()
        tmp = path + ".part"
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        idx = {}

        def fname(kind, c):
            return os.path.join(tmp, f"{kind}_{idx.setdefault(c, len(idx)):04d}.pkl")

        # store x category rows, by category
        msg("Saving inputs: stores…")
        st, as_of = {}, None
        cols = ["ST_CD", "ST_NM", "ZONE_CODE", "REGION_CODE", "LAT", "LON", "SEG", "DIV", "SUB_DIV", "MAJ_CAT",
                "MBQ_BGT", "STOCK_Q", "STOCK_V", "PIPE_Q", "PLAN_SALE_30D", "SALE_LEVERAGE", "PLAN_SEASON", "PLAN_FROM_DT", "PLAN_TO_DT", "ASP",
                "SALE_Q_L30D", "AS_OF_DT", *[f"STOCK_Q_{s}" for s in SLOCS], *[f"PIPE_{p}" for p in PIPES]]
        cur.execute(f"SELECT k.ROLE, {', '.join('b.' + c for c in cols)} FROM {SRC} b JOIN {KEYS} k "
                    f"ON k.ST_CD = b.ST_CD AND k.MAJ_CAT = b.MAJ_CAT ORDER BY b.MAJ_CAT")
        grp, last = {}, None
        for row in cur:
            r = dict(zip(cols, row[1:]))
            if r["MAJ_CAT"] != last:
                if grp:
                    _dump(fname("cat", last), grp)
                grp, last = {}, r["MAJ_CAT"]
            st.setdefault(r["ST_CD"], {"NM": r["ST_NM"], "ZONE": r["ZONE_CODE"], "REGION": r["REGION_CODE"],
                                       "LAT": float(r["LAT"]), "LON": float(r["LON"])})
            r["ROLE"] = row[0]
            r["STOCK_Q"] = sum(_f(r[f"STOCK_Q_{s}"]) for s in USE_SLOCS)   # 0006 / 0017 left out (user 23-10-2026)
            as_of = r["AS_OF_DT"]
            grp[(r["ST_CD"], r["MAJ_CAT"])] = r
        if grp:
            _dump(fname("cat", last), grp)
        hubs = {p: (h, n) for p, h, n in cur.execute(
            "SELECT PLANT, MAX(HUB), MAX(HUB_NAME) FROM V2RETAIL.BRONZE.ZWMHUB01 GROUP BY 1").fetchall()}
        for code, s in st.items():
            s["HUB"], s["HUB_NAME"] = hubs.get(code, (None, None))

        # sending store articles, by category, in pick order
        msg("Saving inputs: sender articles…")
        pcols = ["ST_CD", "MAJ_CAT", "GEN_ART", "ARTICLE", "ARTICLE_DESC", "COLOR", "SIZE", "SZ",
                 *[f"S{s}" for s in SLOCS], "STOCK", "STOCK_V", "GENART_STOCK", "GENART_SALE_L30D",
                 *[g for g in GRID_KEYS if g != "SZ"], "STOCK_DT"]
        cur.execute(f"SELECT {', '.join(pcols)} FROM {POOL} ORDER BY MAJ_CAT")
        stock_dt, pool, last, n = None, collections.defaultdict(list), None, 0

        def flush_pool():
            for arts in pool.values():   # pick order: not sold here, then slowest, then biggest stock
                arts.sort(key=lambda a: (a["TIER"], -a["COVER"], -a["STOCK"], str(a["ARTICLE"])))
            _dump(fname("pool", last), dict(pool))

        for row in cur:
            a = dict(zip(pcols, row))
            if a["MAJ_CAT"] != last:
                if pool:
                    flush_pool()
                pool, last = collections.defaultdict(list), a["MAJ_CAT"]
            stock_dt = a.pop("STOCK_DT")
            a["STOCK"] = int(a["STOCK"])
            a["UV"] = _f(a.pop("STOCK_V")) / max(a["STOCK"], 1)
            sale = _f(a["GENART_SALE_L30D"])
            a["TIER"] = 2 if sale == 0 else 3
            a["COVER"] = _f(a["GENART_STOCK"]) / sale if sale else 0.0
            pool[(a["ST_CD"], a["MAJ_CAT"])].append(a)
            n += 1
            if n % 500000 == 0:
                msg(f"Saving inputs: sender articles {n / 1e5:.0f} L…")
        if pool:
            flush_pool()

        # grid need, by category
        msg("Saving inputs: grid need…")
        cur.execute(f"SELECT ST_CD, MAJ_CAT, GRID, VALUE, CONT, HAVE_Q, SZ_CONT_MONTH, NVL(AUTO_Q, 0) FROM {NEED} ORDER BY MAJ_CAT")
        need, last, sz_month = {}, None, None
        for s, c, g, v, cont, have, m, auto in cur:
            if c != last:
                if need:
                    _dump(fname("need", last), need)
                need, last = {}, c
            need[(s, c, g, v)] = (float(cont or 0), float(have or 0), float(auto or 0))   # auto = grid auto sale plan (12-11-2026)
            sz_month = m or sz_month
        if need:
            _dump(fname("need", last), need)

        files = sorted(os.listdir(tmp))
        if not any(f.startswith("cat_") for f in files) or not any(f.startswith("pool_") for f in files):
            raise RuntimeError("IST grid prep tables are empty or being rebuilt - try again in a few minutes")
        _dump(os.path.join(tmp, "meta.pkl"), {"files": files, "st": st, "cats": idx, "stock_dt": stock_dt, "sz_month": sz_month,
                                              "as_of": as_of, "stamp": stamp, "load_s": round(time.time() - t0, 1)})
        shutil.rmtree(path, ignore_errors=True)
        os.replace(tmp, path)
        for old in glob.glob(os.path.join(CACHE_DIR, "*")):   # earlier days
            if os.path.abspath(old) != os.path.abspath(path):
                shutil.rmtree(old, ignore_errors=True)
        return path
    finally:
        conn.close()
        lock.close()


def _km(a, b):
    p1, p2 = math.radians(a["LAT"]), math.radians(b["LAT"])
    dp, dl = p2 - p1, math.radians(b["LON"] - a["LON"])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def _band(k):
    return ("01. 0-25 KM" if k <= 25 else "02. 25-50 KM" if k <= 50 else "03. 50-100 KM" if k <= 100 else
            "04. 100-150 KM" if k <= 150 else "05. 150-300 KM" if k <= 300 else "06. 300-500 KM" if k <= 500 else "07. 500+ KM")


def _keep_sale(r):   # 30-day sale the sender keeps; MBQ 0 category: MAX(plan, last 30 days sale) (user 24-10-2026)
    if r.get("PLAN_SEASON") in ("W", "PW"):   # 12-11-2026: W / PW keep only the sale plan
        return _f(r["PLAN_SALE_30D"])
    return _f(r["PLAN_SALE_30D"]) if _f(r["MBQ_BGT"]) > 0 else max(_f(r["PLAN_SALE_30D"]), _f(r["SALE_Q_L30D"]))


def _smbq(r):   # MBQ the sending store keeps: 0 for W / PW major categories (user 12-11-2026)
    return 0.0 if r.get("PLAN_SEASON") in ("W", "PW") else _f(r["MBQ_BGT"])


def _can_send(r):    # MBQ > 0, or MBQ 0 but sold in the store in the last 30 days (active, user 24-10-2026)
    return r.get("PLAN_SEASON") in ("W", "PW") or _f(r["MBQ_BGT"]) > 0 or _f(r["SALE_Q_L30D"]) > 0


def _grid_keep(r, x):
    """Sender keep of one grid value: MBQ x cont + MAX(category sale kept x cont, auto sale plan of the value);
    x = (cont, have[, auto]) from IST_GRID_NEED (user 12-11-2026: auto sale plan at grid level)."""
    cont = x[0]
    auto = x[2] if len(x) > 2 else 0.0
    lev = _f(r.get("SALE_LEVERAGE")) or 1.0   # category leverage applies to the grid auto plan too (12-11-2026)
    return _smbq(r) * cont + max(_keep_sale(r) * cont, auto * lev)


def _spare(r):   # sender pipeline counts as its stock, but only stock in the store can move (user 23-10-2026)
    return min(_f(r["STOCK_Q"]) + _f(r["PIPE_Q"]) - _smbq(r) - _keep_sale(r), _f(r["STOCK_Q"]))


def _short(r):
    return _f(r["MBQ_BGT"]) - _f(r["STOCK_Q"]) - _f(r["PIPE_Q"])


ART_COLS = ["NEAREST_RANK", "FROM_ST_CD", "TO_ST_CD", "MAJ_CAT", "KM", "LINE_QTY", "PICK_SEQ", "GEN_ART", "ARTICLE",
            "ARTICLE_DESC", "COLOR", "SIZE", "SZ", "QTY", "VALUE", "FROM_ART_STOCK", *[f"FROM_ART_{s}" for s in SLOCS],
            "FROM_GENART_STOCK", "FROM_GENART_SALE_L30D", "TO_GENART_STOCK", "TO_GENART_SALE_L30D", "PICK_RULE",
            "GRID_VALUES", "STOCK_DT"]


def _plan_cat(c, cat, pool, nd, st, grids, stock_dt, blocked, out_lines, out_arts, out_sizes):
    """One major category. Lines carry their pair sort key (_K) instead of a rank; article / size rows point at the line."""
    snd = [r for r in cat.values() if r["ROLE"] == "S" and _can_send(r) and _spare(r) >= MIN_QTY]
    rcv = [r for r in cat.values() if r["ROLE"] == "R" and _short(r) >= MIN_QTY]
    if not snd or not rcv:
        return
    # hub first (user 23-10-2026): per sending store the short stores are grouped by hub, nearest hub first (km to the
    # hub's nearest short store), inside a hub the nearest short store first (user 24-10-2026), equal km -> higher short
    pairs = []
    for a in snd:
        hubs = collections.defaultdict(list)
        for b in rcv:
            k = _km(st[a["ST_CD"]], st[b["ST_CD"]])
            if a["ST_CD"] != b["ST_CD"] and (MAX_KM is None or k <= MAX_KM):
                hubs[st[b["ST_CD"]].get("HUB") or b["ST_CD"]].append((k, b))
        for hub, lst in hubs.items():
            hk = round(min(k for k, _ in lst), 1)
            for k, b in lst:
                pairs.append((hk, hub, a["ST_CD"], round(k, 1), -_short(b), b["ST_CD"], a, b))
    pairs.sort(key=lambda p: p[:6])

    # grid-value limits, created on first use: receiver need / sender spare in whole pieces
    g_left = {}

    def g_lim(store, g, v, sender):
        key = (store, c, g, v)
        if key not in g_left:
            x = nd.get(key)
            if x is None:
                g_left[key] = None                      # no contribution -> not checked
            else:
                cont, have = x[0], x[1]
                r = cat[(store, c)]
                if sender:   # keeps MBQ x cont + MAX(category sale kept x cont, auto sale plan of this value) (12-11-2026)
                    g_left[key] = max(math.floor(have - _grid_keep(r, x) + 1e-9), 0)
                else:
                    g_left[key] = max(math.floor(_f(r["MBQ_BGT"]) * cont - have + 1e-9), 0)
        return g_left[key]

    # speed-ups (23-10-2026, same result): grid values with nothing left at either end are skipped without a full check,
    # and used-up articles are dropped from the sending store's list (a local copy - the cached pool stays intact)
    vals = collections.defaultdict(list)
    for (s, _, g, v) in nd:
        if g in grids:
            vals[(s, g)].append(v)

    def dead(store, sender):
        out = {}
        for g in grids:
            z = {v for v in vals.get((store, g), ()) if g_lim(store, g, v, sender) == 0}
            if z:
                out[g] = z
        return out

    live = {}
    left_out, left_in, art_left = {}, {}, {}
    sdt = f"{stock_dt:%d-%m-%Y}" if stock_dt else None
    for pk in pairs:
        _, _, ds, k, _, ts, a, b = pk
        ko, ki = (ds, c), (ts, c)
        lo = left_out.setdefault(ko, _spare(a))
        li = left_in.setdefault(ki, _short(b))
        cap = int(min(lo, li))
        if cap < MIN_QTY:
            continue
        took, used, total = [], collections.Counter(), 0
        plist = live.get(ko)
        if plist is None:
            plist = live[ko] = list(pool.get(ko, ()))
        dr, dsd = dead(ts, False), dead(ds, True)
        for art in plist:
            if total >= cap:
                break
            if dr or dsd:
                skip = False
                for g, z in dr.items():
                    if (art["SZ"] if g == "SZ" else art[g]) in z:
                        skip = True
                        break
                if not skip:
                    for g, z in dsd.items():
                        if (art["SZ"] if g == "SZ" else art[g]) in z:
                            skip = True
                            break
                if skip:
                    blocked[next(iter(dr or dsd))] += 1
                    continue
            aid = (ds, art["ARTICLE"])
            have = art_left.get(aid, art["STOCK"])
            if have <= 0:
                continue
            q, limit_by = min(have, cap - total), None
            for g in grids:
                v = art["SZ"] if g == "SZ" else art[g]
                if v is None:
                    continue
                for store, sender in ((ts, False), (ds, True)):
                    lim = g_lim(store, g, v, sender)
                    if lim is None:
                        continue
                    lim -= used[(store, c, g, v)]
                    if lim < q:
                        q, limit_by = lim, g
                if q <= 0:
                    break
            if q <= 0:
                blocked[limit_by] += 1
                continue
            for g in grids:
                v = art["SZ"] if g == "SZ" else art[g]
                if v is not None:
                    used[(ts, c, g, v)] += q
                    used[(ds, c, g, v)] += q
            took.append((art, q))
            total += q
        if total < MIN_QTY:
            continue
        # commit the line
        left_out[ko] -= total
        left_in[ki] -= total
        for key, q in used.items():
            if g_left.get(key) is not None:
                g_left[key] -= q
        tstk, s30 = _f(b["STOCK_Q"]), _f(b["SALE_Q_L30D"])
        gone = False
        peer = round(s30 / (s30 + tstk), 4) if s30 + tstk > 0 else 0.0
        value = 0.0
        fs, tsn = st[ds], st[ts]
        line = {"FROM_ST_CD": ds, "FROM_ST_NM": fs["NM"], "FROM_ZONE": fs["ZONE"], "FROM_REGION": fs["REGION"],
                "TO_ST_CD": ts, "TO_ST_NM": tsn["NM"], "TO_ZONE": tsn["ZONE"], "TO_REGION": tsn["REGION"],
                "TO_HUB": tsn.get("HUB"), "TO_HUB_NAME": tsn.get("HUB_NAME"),
                "ZONE_MATCH": "SAME ZONE" if fs["ZONE"] == tsn["ZONE"] else "CROSS ZONE",
                "SEG": a["SEG"], "DIV": a["DIV"], "SUB_DIV": a["SUB_DIV"], "MAJ_CAT": c, "KM": k, "KM_BAND": _band(k),
                "NEAREST_RANK": None, "QTY": total, "CAT_QTY": cap, "_K": pk[:6]}
        szs = {}
        for seq, (art, q) in enumerate(took, 1):
            aid = (ds, art["ARTICLE"])
            art_left[aid] = art_left.get(aid, art["STOCK"]) - q
            gone = gone or art_left[aid] <= 0
            value += q * art["UV"]
            gv = "; ".join(f"{g}={art['SZ'] if g == 'SZ' else art[g]}" for g in grids
                           if (art["SZ"] if g == "SZ" else art[g]) is not None)
            out_arts.append([line, ds, ts, c, k, total, seq, art["GEN_ART"], art["ARTICLE"], art["ARTICLE_DESC"],
                             art["COLOR"], art["SIZE"], art["SZ"], q, round(q * art["UV"], 2), art["STOCK"],
                             *[_f(art[f"S{s}"]) for s in SLOCS], _f(art["GENART_STOCK"]),
                             _f(art["GENART_SALE_L30D"]), None, None,
                             "NO SALE HERE" if art["TIER"] == 2 else "SLOW HERE", gv, sdt])
            # line x size roll-up (user 23-10-2026); contribution / have figures are before this plan moves anything
            sz = art["SZ"] or "NO SIZE"
            r = szs.get(sz)
            if r is None:
                r = szs[sz] = {"_L": line, "NEAREST_RANK": None, "FROM_ST_CD": ds, "TO_ST_CD": ts,
                               "TO_HUB": tsn.get("HUB"), "MAJ_CAT": c, "KM": k, "SZ": sz, "QTY": 0, "ARTICLES": 0,
                               "VALUE": 0.0}
                tn, fn = nd.get((ts, c, "SZ", sz)), nd.get((ds, c, "SZ", sz))
                if tn:
                    r.update(TO_SZ_CONT=round(tn[0], 4), TO_SZ_TARGET=round(_f(b["MBQ_BGT"]) * tn[0], 1),
                             TO_SZ_HAVE=round(tn[1]), TO_SZ_NEED=round(_f(b["MBQ_BGT"]) * tn[0] - tn[1], 1))
                if fn:
                    keep = _grid_keep(a, fn)
                    r.update(FROM_SZ_HAVE=round(fn[1]), FROM_SZ_KEEP=round(keep, 1), FROM_SZ_SPARE=round(fn[1] - keep, 1))
            r["QTY"] += q
            r["ARTICLES"] += 1
            r["VALUE"] = round(r["VALUE"] + q * art["UV"], 2)
        out_sizes.extend(szs.values())
        if gone:
            live[ko] = [x for x in plist if art_left.get((ds, x["ARTICLE"]), x["STOCK"]) > 0]
        line.update({"FROM_STOCK": _f(a["STOCK_Q"]), **{f"FROM_STOCK_{s}": _f(a[f"STOCK_Q_{s}"]) for s in SLOCS},
                     "FROM_MBQ": _smbq(a), "FROM_SALE_30D": _keep_sale(a),
                     "FROM_PIPELINE": _f(a["PIPE_Q"]),
                     "FROM_EXCESS_NO_SALE": max(min(_f(a["STOCK_Q"]) + _f(a["PIPE_Q"]) - _smbq(a), _f(a["STOCK_Q"])), 0),
                     "FROM_EXCESS": max(_spare(a), 0),
                     "TO_STOCK": tstk, **{f"TO_STOCK_{s}": _f(b[f"STOCK_Q_{s}"]) for s in SLOCS},
                     "TO_PIPELINE": _f(b["PIPE_Q"]), **{f"TO_PIPE_{p}": _f(b[f"PIPE_{p}"]) for p in PIPES},
                     "TO_MBQ": _f(b["MBQ_BGT"]), "TO_SHORT": max(_short(b), 0), "STOCK_VALUE": round(value, 2),
                     "EXTRA_SALE_30D": round(total * peer * _f(b["ASP"]), 2)})
        out_lines.append(line)


def plan(grids: list[str], progress=None, path=None) -> dict:
    """Build the transfer plan for the chosen grids one major category at a time:
    {lines, arts (tuples in ART_COLS order), sizes, blocked, ...}. Ranks follow the same order as one big run."""
    grids = [g for g in GRID_KEYS if g in set(grids)]
    say = progress or (lambda m: None)
    path = path or build_cache(say)
    meta = _load(os.path.join(path, "meta.pkl"))
    st, cats = meta["st"], meta["cats"]
    lines, arts, sizes, blocked = [], [], [], collections.Counter()
    for i, (c, n) in enumerate(cats.items(), 1):
        if i == 1 or i % 10 == 0:
            say(f"Allocating… category {i:,} of {len(cats):,}, {len(lines):,} lines so far")
        f = os.path.join(path, f"cat_{n:04d}.pkl")
        if not os.path.exists(f):
            continue
        pf, nf = os.path.join(path, f"pool_{n:04d}.pkl"), os.path.join(path, f"need_{n:04d}.pkl")
        _plan_cat(c, _load(f), _load(pf) if os.path.exists(pf) else {}, _load(nf) if os.path.exists(nf) else {},
                  st, grids, meta["stock_dt"], blocked, lines, arts, sizes)
    # global rank: pair key across all categories (ties keep category order, as the sort in one big run did)
    for j, l in enumerate(lines):
        l["_K"] = (*l["_K"], j)
    lines.sort(key=lambda l: l["_K"])
    for rank, l in enumerate(lines, 1):
        l["NEAREST_RANK"] = rank
        del l["_K"]
    arts = sorted((tuple([a[0]["NEAREST_RANK"], *a[1:]]) for a in arts), key=lambda a: (a[0], a[6]))
    for s in sizes:
        s["NEAREST_RANK"] = s.pop("_L")["NEAREST_RANK"]
    sizes.sort(key=lambda r: (r["NEAREST_RANK"], -r["QTY"]))
    return {"lines": lines, "arts": arts, "sizes": sizes, "blocked": dict(blocked),
            "stock_dt": meta["stock_dt"], "as_of": meta["as_of"], "sz_month": meta["sz_month"], "stamp": meta["stamp"]}


SIZE_COLS = ["NEAREST_RANK", "FROM_ST_CD", "TO_ST_CD", "TO_HUB", "MAJ_CAT", "KM", "SZ", "QTY", "ARTICLES", "VALUE",
             "TO_SZ_CONT", "TO_SZ_TARGET", "TO_SZ_HAVE", "TO_SZ_NEED", "FROM_SZ_HAVE", "FROM_SZ_KEEP", "FROM_SZ_SPARE"]


def size_rows(res: dict) -> list[dict]:
    """Line x size roll-up of a plan's articles (user 23-10-2026: transfer list at maj cat x size). Receiver size target =
    MBQ x budget size contribution, have = size stock + pipeline, need = target - have; sender keep = (MBQ + 30D sale) x
    contribution, spare = size stock + pipeline - keep. Worked out during the build since 24-10-2026."""
    return res["sizes"]


# ---- plans on disk: <id>.json status (written by the build process) + <id>.pkl result ----
def _meta_file(pid):
    return os.path.join(PLAN_DIR, f"{pid}.json")


def _read_meta(pid):
    try:
        with open(_meta_file(pid), encoding="utf-8") as fh:
            m = json.load(fh)
    except (OSError, ValueError):
        return None
    for k in ("started", "done_at", "beat"):
        m[k] = dt.datetime.fromisoformat(m[k]) if m.get(k) else None
    if m["state"] in ("queued", "running") and m.get("beat") and \
            (dt.datetime.now() - m["beat"]).total_seconds() > DEAD_S:
        m["state"], m["msg"] = "error", "Build process stopped - build it again"
    return m


def _write_meta(m):
    out = {k: (v.isoformat() if isinstance(v, dt.datetime) else v) for k, v in m.items() if k != "result"}
    tmp = _meta_file(m["id"]) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    os.replace(tmp, _meta_file(m["id"]))


def _all_meta():
    ms = [m for m in (_read_meta(os.path.basename(f)[:-5]) for f in glob.glob(os.path.join(PLAN_DIR, "*.json"))) if m]
    return sorted(ms, key=lambda m: m["started"], reverse=True)


def _spawn(pid):
    """Start the build process; it outlives a portal restart (breaks away from the scheduled task's job when allowed)."""
    args = [sys.executable, os.path.abspath(__file__), "--build", pid]
    base = 0x08000000 | 0x00004000    # CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS
    try:
        subprocess.Popen(args, cwd=HERE, creationflags=base | 0x01000000, close_fds=True)   # + CREATE_BREAKAWAY_FROM_JOB
    except OSError:
        subprocess.Popen(args, cwd=HERE, creationflags=base, close_fds=True)


def start(grids: list[str], user: str) -> dict:
    grids = [g for g in GRID_KEYS if g in set(grids)]
    os.makedirs(PLAN_DIR, exist_ok=True)
    stamp = current_stamp()
    with _LOCK:
        ms = _all_meta()
        for m in ms:   # same grids already built on today's inputs, or still building -> reuse
            if m["grids"] == grids and (m["state"] in ("queued", "running") or
                                        (m["state"] == "done" and m.get("stamp") == stamp)):
                return _public(m)
        for m in ms[KEEP_PLANS - 1:]:
            if m["state"] not in ("queued", "running"):
                for ext in (".json", ".pkl"):
                    try:
                        os.remove(os.path.join(PLAN_DIR, m["id"] + ext))
                    except OSError:
                        pass
                _LOADED.pop(m["id"], None)
        now = dt.datetime.now()
        m = {"id": uuid.uuid4().hex[:10], "grids": grids, "user": user, "state": "queued", "msg": "Starting…",
             "started": now, "done_at": None, "beat": now, "stamp": stamp, "lines": 0, "qty": 0, "blocked": None}
        _write_meta(m)
    _spawn(m["id"])
    return _public(m)


def _public(p):
    return {"id": p["id"], "grids": p["grids"], "state": "running" if p["state"] == "queued" else p["state"],
            "msg": p["msg"], "user": p["user"], "started": f"{p['started']:%d-%m-%Y %H:%M:%S}",
            "secs": round(((p["done_at"] or dt.datetime.now()) - p["started"]).total_seconds()),
            "lines": p.get("lines", 0), "qty": p.get("qty", 0), "blocked": p.get("blocked")}


def status(pid: str) -> dict | None:
    p = _read_meta(pid)
    return _public(p) if p else None


def plans() -> list[dict]:
    return [_public(m) for m in _all_meta()[:KEEP_PLANS]]


def get(pid: str) -> dict | None:
    """Finished plan with its result (read from disk on first use; the last LOADED_MAX opened stay in memory)."""
    with _LOCK:
        if pid in _LOADED:
            _LOADED.move_to_end(pid)
            return _LOADED[pid]
        m = _read_meta(pid)
        if not m or m["state"] != "done":
            return None
        try:
            res = _load(os.path.join(PLAN_DIR, f"{pid}.pkl"))
        except OSError:
            return None
        res["arts"] = [dict(zip(ART_COLS, a)) for a in res["arts"]]
        m["result"] = res
        _LOADED[pid] = m
        while len(_LOADED) > LOADED_MAX:
            _LOADED.popitem(last=False)
        return m


def label(p) -> str:
    return ", ".join(p["grids"]) or "category only"


# ---- build process: python ist_grid.py --build <id> ----
def _build(pid):
    m = _read_meta(pid)
    stop = threading.Event()

    def beat():   # keeps the status fresh while a long query runs
        while not stop.wait(BEAT_S):
            m["beat"] = dt.datetime.now()
            _write_meta(m)

    def say(msg):
        m["msg"], m["beat"] = msg, dt.datetime.now()
        _write_meta(m)

    threading.Thread(target=beat, daemon=True).start()
    lock = _lock(LOCK_FILE, lambda: say("Waiting for another build to finish…"))   # one build at a time on this PC
    try:
        m["state"] = "running"
        say("Loading inputs…")
        res = plan(m["grids"], say)
        _dump(os.path.join(PLAN_DIR, f"{pid}.pkl"), res)
        m.update(state="done", done_at=dt.datetime.now(), stamp=res["stamp"], lines=len(res["lines"]),
                 qty=sum(l["QTY"] for l in res["lines"]), blocked=res["blocked"])
        m["msg"] = f"{m['lines']:,} lines, {m['qty']:,.0f} pc"
    except Exception as e:  # shown on the page
        m["state"], m["msg"] = "error", f"{type(e).__name__}: {e}"
    finally:
        stop.set()
        m["beat"] = dt.datetime.now()
        _write_meta(m)
        lock.close()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--build":
        _build(sys.argv[2])
    elif len(sys.argv) == 2 and sys.argv[1] == "--cache":   # save today's inputs ahead of the first build
        print(build_cache())
