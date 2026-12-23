"""Variant Explorer: Variant Article Data as a fast drill-down tree (V2Pulse addition, not a DFS port).

WHY A SUMMARY TABLE. Variant Article Data reads the day-wise facts live (BRONZE.DAY_WISE_ST_VAR_SALE ~10 crore rows,
DAY_WISE_ST_VAR_STOCK ~135 crore rows, 3 crore store x variant keys a day) - right for a grid, far too slow for a tree
that re-groups on every click. So once a day the worker materialises the SAME query that page runs (sf_var_combined._build,
one day, all stores) into three tables in V2RETAIL.PULSE (owned by DATA_PLATFORM_ADMIN, the role the MIS module uses):

    VAR_EXP_VARIANT   store x variant              (~3 crore rows)   every level
    VAR_EXP_GENART    store x generic article      (~1.2 crore)      levels above colour / size / variant
    VAR_EXP_TOP       store x division..segment    (small)           store and category levels only

Every number is therefore the Variant Article Data number for that day by construction - no second definition of
sale, stock, GRC or PO exists here. A click groups the smallest table that holds every level it needs.

WHEN IT BUILDS. Job var_explorer_build (worker, every 10 min) builds when BRONZE.MIS_LOAD_RUN shows an all-store sale
AND stock load finished for a newer day than the summary holds, or any load finished after the last build (a reload
changes YTD), and nothing is RUNNING; or when a mis.admin asks. Only between 05:00 and 15:00 IST unless asked. The
build runs in a background thread (minutes), into *_NEW tables that are then SWAPped in, so readers never see a
half-built table. VAR_EXP_META logs every build.
"""
import collections
import io
import json
import logging
import queue
import socket
import threading
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from .. import db
from ..iam.context import Ctx
from ..web import require

log = logging.getLogger("pulse.var_explorer")
router = APIRouter(prefix="/api/v1/mis/var-explorer", tags=["mis"])
VIEW, EXPORT, ADMIN = "mis.view", "mis.export", "mis.admin"
SCH = "V2RETAIL.PULSE"
T_VAR, T_GEN, T_TOP, T_META = f"{SCH}.VAR_EXP_VARIANT", f"{SCH}.VAR_EXP_GENART", f"{SCH}.VAR_EXP_TOP", f"{SCH}.VAR_EXP_META"
TABLES = [T_TOP, T_GEN, T_VAR]          # tier 0, 1, 2
IST = timezone(timedelta(hours=5, minutes=30))
HOST = socket.gethostname()
JOB = "var_explorer_build"

# ── the levels a user can drill by: key -> (label, value column, label column or None, tier) ─────────────
# tier = the smallest table that carries the column (0 TOP, 1 GENART, 2 VARIANT).
LEVELS = collections.OrderedDict([
    ("ZONE", ("Zone", "ZONE", None, 0)),
    ("REG", ("Region", "REG", None, 0)),
    ("STATE", ("State", "STATE", None, 0)),
    ("ST_TYP", ("Plant type", "ST_TYP", None, 0)),
    ("RDC", ("RDC", "RDC_CD", "RDC_NM", 0)),
    ("ST", ("Store", "ST_CD", "ST_NM", 0)),
    ("DIV", ("Division", "DIV", None, 0)),
    ("SUB_DIV", ("Sub-division", "SUB_DIV", None, 0)),
    ("MAJ_CAT", ("Maj-cat", "MAJ_CAT", None, 0)),
    ("MC", ("MC", "MC_DESC", None, 0)),
    ("SEG", ("Segment", "SEG", None, 0)),
    ("REG_SEG", ("Range segment", "REG_SEG", None, 0)),
    ("VENDOR", ("Vendor", "VENDOR_NAME", None, 1)),
    ("MRP", ("MRP", "MRP", None, 1)),
    ("GEN_ART", ("Gen article", "GEN_ART_NUMBER", "GEN_ART_DESC", 1)),
    ("COLOR", ("Colour", "COLOR", None, 2)),
    ("SIZE", ("Size", "SIZE_1", None, 2)),
    ("VARIANT", ("Variant", "ARTICLE_NUMBER", "ARTICLE_DESC", 2)),
])
PRESETS = {"store": ["ZONE", "REG", "ST", "DIV", "SUB_DIV", "MAJ_CAT", "GEN_ART", "VARIANT"],
           "product": ["DIV", "SUB_DIV", "MAJ_CAT", "GEN_ART", "VARIANT", "ST"]}

# ── measures. Windows are the engine's own (sf_var_combined.SALE_WINDOWS), anchored on the as-of day. ─────
WINDOWS = collections.OrderedDict([("TD", "TD"), ("MTD", "MTD"), ("L7D", "LAST_7DAYS"), ("L4W", "LAST_4WEEK"),
                                   ("QTR", "QTR"), ("YTD", "YTD"), ("LYM", "LYSP_MONTH")])
WIN_LABEL = {"TD": "TD", "MTD": "MTD", "L7D": "Last 7 days", "L4W": "Last 4 weeks", "QTR": "QTR", "YTD": "YTD",
             "LYM": "LYSP month"}
WIN_MEAS = [("SALE_V", "S_{w}__SALE_V"), ("SALE_Q", "S_{w}__SALE_Q"), ("GM_V", "S_{w}__GM_V"),
            ("DISC_V", "S_{w}__DISCOUNT_V"), ("GRC_Q", "G_{w}__GRC_Q"), ("GRC_V", "G_{w}__GRC_V")]
# Stock at the end of the as-of day: TOTAL_STORE_STOCK is the engine composite (store + in transit + packed for it);
# 0001 is the main storage location at every plant (what a DC / hub holds); 0099 is in transit.
FLAT_MEAS = [("STK_V", "K_TOTAL_STORE_STOCK__STOCK_V"), ("STK_Q", "K_TOTAL_STORE_STOCK__STOCK_Q"),
             ("ET01_V", "K_0001__STOCK_V"), ("ET01_Q", "K_0001__STOCK_Q"),
             ("TRN_V", "K_0099__STOCK_V"), ("TRN_Q", "K_0099__STOCK_Q"),
             ("PO_PEND_Q", "O_PO__PO_PEND_Q"), ("PO_PEND_V", "O_PO__PO_PEND_V"),
             ("PO_OVD_Q", "O_PO__PO_OVD_Q"), ("PO_OVD_V", "O_PO__PO_OVD_V"),
             ("PO_ORD_Q", "O_PO__PO_ORD_Q"), ("PO_ORD_V", "O_PO__PO_ORD_V")]
COUNTS = ["N_VAR", "N_SALE_STK", "N_STK_NOSALE", "N_SALE_NOSTK"]
MEAS_COLS = [f"{w}_{m}" for w in WINDOWS for m, _ in WIN_MEAS] + [m for m, _ in FLAT_MEAS] + COUNTS
ENGINE_TAGS = ["0001", "0099", "TOTAL_STORE_STOCK"]


def _cols_for_tier(tier):
    out = []
    for _k, (_lab, col, lab_col, t) in LEVELS.items():
        if t <= tier:
            out.append(col)
            if lab_col:
                out.append(lab_col)
    return out


# ══ Snowflake access ══════════════════════════════════════════════════════════════════════════════════
def _connect(compute=False):
    from ..data.snowflake import connect
    return connect(profile="mis", warehouse="compute" if compute else "read", tag={"module": "mis-var-explorer"})


_POOL: "queue.LifoQueue" = queue.LifoQueue(maxsize=4)


def _read(sql, params=None):
    """Interactive read on a pooled connection - opening one per click would cost about a second by itself."""
    try:
        conn = _POOL.get_nowait()
    except queue.Empty:
        conn = _connect()
    try:
        cur = conn.cursor()
        cur.execute(sql, params or None)
        names = [c[0] for c in cur.description]
        rows = cur.fetchall()
    except Exception:
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass
        raise
    try:
        _POOL.put_nowait(conn)
    except queue.Full:
        conn.close()
    return names, rows


_CACHE: "collections.OrderedDict[str, dict]" = collections.OrderedDict()
_CACHE_MAX = 3000
_cache_lock = threading.Lock()


_INFLIGHT = {}   # key -> [Event, result, error]: one Snowflake query per key at a time
_INFLIGHT_WAIT_S = 900   # 15 min: longer than a heavy query takes; only a stuck one is run again


def _cached(key, fn):
    """The cached answer for key, else fn(). 22-Dec-2026: while fn() runs for a key, a second caller with the same key (a reload,
    a second tab, the same report opened by a colleague) waits for that answer instead of sending the same query again - on the
    X-Small warehouse two copies of a heavy query each took twice as long."""
    with _cache_lock:
        if key in _CACHE:
            _CACHE.move_to_end(key)
            return _CACHE[key]
        slot = _INFLIGHT.get(key)
        mine = slot is None
        if mine:
            slot = _INFLIGHT[key] = [threading.Event(), None, None]
    if not mine:
        # never wait without end: if the first caller has not answered within _INFLIGHT_WAIT_S (a cancelled or stuck
        # query), run the query ourselves as before
        if slot[0].wait(_INFLIGHT_WAIT_S):
            if slot[2] is not None:
                raise slot[2]
            return slot[1]
        log.warning("explorer cache: waited %ss for a running query, running it again", _INFLIGHT_WAIT_S)
        return fn()
    try:
        val = fn()
        slot[1] = val
        with _cache_lock:
            _CACHE[key] = val
            while len(_CACHE) > _CACHE_MAX:
                _CACHE.popitem(last=False)
        return val
    except BaseException as e:
        slot[2] = e
        raise
    finally:
        with _cache_lock:
            _INFLIGHT.pop(key, None)
        slot[0].set()


_META_CACHE = {"at": 0.0, "val": None}


def _meta(refresh=False):
    """The latest successful build (and any build in progress), cached for a minute."""
    if not refresh and _META_CACHE["val"] is not None and time.time() - _META_CACHE["at"] < 60:
        return _META_CACHE["val"]
    try:
        _n, rows = _read(f"SELECT BUILD_ID, AS_OF, STATUS, STARTED_AT, FINISHED_AT, ROWS_VARIANT, ROWS_GENART, ROWS_TOP,"
                         f" SECONDS, SALE_SOURCE, ERROR, REQUESTED_BY FROM {T_META} ORDER BY BUILD_ID DESC LIMIT 20")
    except Exception as e:  # noqa: BLE001 - the table does not exist before the first build
        if "does not exist" in str(e) or "not authorized" in str(e):
            rows = []
        else:
            raise
    keys = ["build_id", "as_of", "status", "started_at", "finished_at", "rows_variant", "rows_genart", "rows_top",
            "seconds", "sale_source", "error", "requested_by"]
    hist = [dict(zip(keys, r)) for r in rows]
    for h in hist:
        for k in ("as_of", "started_at", "finished_at"):
            h[k] = h[k].isoformat() if h[k] is not None and hasattr(h[k], "isoformat") else h[k]
    ok = next((h for h in hist if h["status"] == "OK"), None)
    val = {"ready": ok, "latest": hist[0] if hist else None, "history": hist[:10]}
    _META_CACHE.update(at=time.time(), val=val)
    return val


# ══ the build ═════════════════════════════════════════════════════════════════════════════════════════
def _ensure_meta(cur):
    cur.execute(f"CREATE TABLE IF NOT EXISTS {T_META} (BUILD_ID NUMBER AUTOINCREMENT, AS_OF DATE, STATUS VARCHAR,"
                f" REQUESTED_BY VARCHAR, STARTED_AT TIMESTAMP_NTZ, FINISHED_AT TIMESTAMP_NTZ, ROWS_VARIANT NUMBER,"
                f" ROWS_GENART NUMBER, ROWS_TOP NUMBER, SECONDS NUMBER, SALE_SOURCE VARCHAR, ERROR VARCHAR, HOST VARCHAR)")


NOW_IST = "CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ"
# The newest day with an all-store sale AND stock load that finished, and whether any load is still running.
LOAD_STATE_SQL = """
SELECT LEAST(MAX(IFF(KIND = 'sale' AND STATUS = 'SUCCESS' AND NVL(N_STORES, 0) = 0, TO_DT, NULL)),
             MAX(IFF(KIND = 'stock' AND STATUS = 'SUCCESS' AND NVL(N_STORES, 0) = 0, TO_DT, NULL))) AS READY_DAY,
       CONVERT_TIMEZONE('Asia/Kolkata', MAX(IFF(KIND IN ('sale', 'stock') AND STATUS = 'SUCCESS', FINISHED_AT, NULL)))
           ::TIMESTAMP_NTZ AS LAST_FINISH_IST,
       COUNT_IF(KIND IN ('sale', 'stock', 'kpi') AND STATUS = 'RUNNING'
                AND STARTED_AT > DATEADD(hour, -6, CURRENT_TIMESTAMP())) AS RUNNING
  FROM V2RETAIL.BRONZE.MIS_LOAD_RUN
 WHERE STARTED_AT > DATEADD(day, -30, CURRENT_TIMESTAMP())"""


# 25-Nov-2026 (credit review: one morning had 4 ST-ARTICLE + 5 ST-MJ + 2 each of the others, ~3 h of AKS_WH_L for
# one day of data). Holds a scheduled same-day rebuild while it would only redo work:
#   - the new day is not loaded yet (05:00 pass): a reload of yesterday's data waits for today's load, which
#     rebuilds anyway (it used to rebuild the old day at 05:00 and again at 05:25);
#   - a same-day trigger (reload, DFS view republish, window-average rebuild) less than SETTLE_MIN old: DFS
#     republishes its views twice within minutes and two jobs rebuild the window averages, so wait until quiet
#     and build once. A new day, a first build and a manual Rebuild are never held.
SETTLE_MIN = 15


def rebuild_guard(requested, ok, ready, finish_ist, src_changed=None):
    """None to build now, else the tick outcome to return instead."""
    if requested or ok is None or ready is None or ready > ok[0]:
        return None
    now = datetime.now(IST)
    if ready < now.date() - timedelta(days=1):
        return {"waiting_for_load": True, "held": "new day not loaded yet"}
    trig = [t for t in (finish_ist, src_changed) if t is not None and t > ok[1]]
    if trig and (now.replace(tzinfo=None) - max(trig)).total_seconds() < SETTLE_MIN * 60:
        return {"settling": max(trig).isoformat()}
    return None


def build_sql(as_of: str):
    """(variant CTAS select, use_stored) - the Variant Article Data query for one day, all stores, unordered."""
    from ..mis_engine.routes import sf_var_combined as vc
    req = vc.CombinedReq(from_date=as_of, to_date=as_of, stock_tags=ENGINE_TAGS, ref_grc=True, ref_po=True,
                         sale_source="auto")
    return req, vc


def _variant_select(data_sql):
    dims = _cols_for_tier(2)
    meas = []
    for w, eng in WINDOWS.items():
        for m, src in WIN_MEAS:
            meas.append(f'q."{src.format(w=eng)}" AS {w}_{m}')
    meas += [f'q."{src}" AS {m}' for m, src in FLAT_MEAS]
    sale = "NVL(q.\"S_TD__SALE_Q\", 0) <> 0"
    stock = "(NVL(q.\"K_TOTAL_STORE_STOCK__STOCK_Q\", 0) > 0 OR NVL(q.\"K_0001__STOCK_Q\", 0) > 0)"
    meas += ["1 AS N_VAR", f"IFF({sale} AND {stock}, 1, 0) AS N_SALE_STK",
             f"IFF(NOT ({sale}) AND {stock}, 1, 0) AS N_STK_NOSALE", f"IFF({sale} AND NOT {stock}, 1, 0) AS N_SALE_NOSTK"]
    sel = ", ".join([f"q.{c}" for c in dims] + meas)
    return f"SELECT {sel} FROM ({data_sql}) q"


def _rollup_select(src, tier):
    dims = _cols_for_tier(tier)
    sums = ", ".join(f"SUM({m}) AS {m}" for m in MEAS_COLS)
    return f"SELECT {', '.join(dims)}, {sums} FROM {src} GROUP BY {', '.join(dims)} ORDER BY MAJ_CAT, ST_CD"


def build(as_of: str | None = None, requested_by: str = "schedule") -> dict:
    """Materialise the three tables for `as_of` (default: the newest fully loaded day). Blocking - minutes."""
    t0 = time.time()
    conn = _connect(compute=True)
    bid = None
    try:
        cur = conn.cursor()
        _ensure_meta(cur)
        if not as_of:
            cur.execute(LOAD_STATE_SQL)
            ready = cur.fetchone()[0]
            if not ready:
                raise RuntimeError("BRONZE.MIS_LOAD_RUN shows no finished all-store sale and stock load in 30 days")
            as_of = ready.isoformat()
        cur.execute(f"INSERT INTO {T_META} (AS_OF, STATUS, REQUESTED_BY, STARTED_AT, HOST) "
                    f"SELECT %s, 'BUILDING', %s, {NOW_IST}, %s", (as_of, requested_by, HOST))
        cur.execute(f"SELECT MAX(BUILD_ID) FROM {T_META} WHERE STATUS = 'BUILDING' AND HOST = %s", (HOST,))
        bid = cur.fetchone()[0]
        req, vc = build_sql(as_of)
        use_stored, src = vc._resolve_source(cur, req, as_of, as_of)
        data_sql, _count_sql, _cols = vc._build(req, use_stored, ordered=False)
        cur.execute(f"CREATE OR REPLACE TABLE {T_VAR}_NEW AS {_variant_select(data_sql)} ORDER BY MAJ_CAT, ST_CD")
        cur.execute(f"CREATE OR REPLACE TABLE {T_GEN}_NEW AS {_rollup_select(T_VAR + '_NEW', 1)}")
        cur.execute(f"CREATE OR REPLACE TABLE {T_TOP}_NEW AS {_rollup_select(T_VAR + '_NEW', 0)}")
        counts = []
        for t in (T_VAR, T_GEN, T_TOP):
            cur.execute(f"SELECT COUNT(*) FROM {t}_NEW")
            counts.append(cur.fetchone()[0])
        for t in (T_VAR, T_GEN, T_TOP):
            name = t.split(".")[-1]
            cur.execute(f"SHOW TABLES LIKE '{name}' IN SCHEMA {SCH}")
            if cur.fetchone():
                cur.execute(f"ALTER TABLE {t} SWAP WITH {t}_NEW")
                cur.execute(f"DROP TABLE {t}_NEW")
            else:
                cur.execute(f"ALTER TABLE {t}_NEW RENAME TO {t}")
        secs = int(time.time() - t0)
        cur.execute(f"UPDATE {T_META} SET STATUS = 'OK', FINISHED_AT = {NOW_IST}, ROWS_VARIANT = %s, ROWS_GENART = %s,"
                    f" ROWS_TOP = %s, SECONDS = %s, SALE_SOURCE = %s WHERE BUILD_ID = %s",
                    (counts[0], counts[1], counts[2], secs, src, bid))
        with _cache_lock:
            _CACHE.clear()
        _META_CACHE["val"] = None
        return {"as_of": as_of, "rows": counts, "seconds": secs, "sale_source": src}
    except Exception as e:
        log.exception("variant explorer build failed")
        if bid is not None:
            try:
                conn.cursor().execute(f"UPDATE {T_META} SET STATUS = 'FAILED', FINISHED_AT = {NOW_IST}, SECONDS = %s,"
                                      f" ERROR = %s WHERE BUILD_ID = %s", (int(time.time() - t0), str(e)[:4000], bid))
            except Exception:  # noqa: BLE001
                pass
        raise
    finally:
        conn.close()


_thread = {"t": None}
GATE_OBJECTS = (T_META, "V2RETAIL.BRONZE.MIS_LOAD_RUN")
IDLE_OUTCOMES = {"up_to_date", "outside_hours", "no_load_found", "waiting_for_load"}


def tick() -> dict:
    """Worker job (every 10 min). Asks first, without a warehouse, whether the build table or the MIS load log
    changed since the last check that found nothing to do; only then opens an AKS_WH_XS session (_tick_full).
    Before, every tick woke the warehouse around the clock just to learn there was nothing to do."""
    from ..data import wake_gate
    t = _thread["t"]
    if t is not None and t.is_alive():
        return {"building": True}
    in_hours = 5 <= datetime.now(IST).hour < 15
    skip, toks = wake_gate.check("var_explorer", GATE_OBJECTS, in_hours)
    if skip:
        return {"no_change": True}
    out = _tick_full()
    if IDLE_OUTCOMES & set(out):
        wake_gate.idle("var_explorer", toks, in_hours)
    else:
        wake_gate.busy("var_explorer")
    return out


def _tick_full() -> dict:
    """Start a build in the background when a newer day is loaded, data was reloaded, or one was asked for."""
    t = _thread["t"]
    if t is not None and t.is_alive():
        return {"building": True}
    hour = datetime.now(IST).hour
    conn = _connect(compute=False)
    try:
        cur = conn.cursor()
        _ensure_meta(cur)
        cur.execute(f"SELECT STATUS, AS_OF, STARTED_AT, REQUESTED_BY, BUILD_ID FROM {T_META} ORDER BY BUILD_ID DESC LIMIT 1")
        last = cur.fetchone()
        requested = last is not None and last[0] == "REQUESTED"
        if last is not None and last[0] == "BUILDING":
            # a build another process started: leave it unless it is clearly dead (worker restarted mid-build)
            cur.execute(f"SELECT DATEDIFF(minute, STARTED_AT, {NOW_IST}) FROM {T_META} WHERE BUILD_ID = %s", (last[4],))
            if cur.fetchone()[0] < 180:
                return {"building_elsewhere": True}
            cur.execute(f"UPDATE {T_META} SET STATUS = 'FAILED', ERROR = 'stopped answering (worker restarted?)'"
                        f" WHERE BUILD_ID = %s", (last[4],))
        cur.execute(f"SELECT AS_OF, STARTED_AT FROM {T_META} WHERE STATUS = 'OK' ORDER BY BUILD_ID DESC LIMIT 1")
        ok = cur.fetchone()
        if not requested and ok is not None and not (5 <= hour < 15):
            return {"outside_hours": True}
        cur.execute(LOAD_STATE_SQL)
        ready, finish_ist, running = cur.fetchone()
        if running and not requested:
            return {"waiting_for_load": True}
        if ready is None:
            return {"no_load_found": True}
        # a load that finished after the last build started (both IST) means the summary may be stale - a reload of an
        # older day still moves MTD / YTD
        need = requested or ok is None or ready > ok[0] or (finish_ist is not None and finish_ist > ok[1])
        if need:
            _hold = rebuild_guard(requested, ok, ready, finish_ist)
            if _hold:
                return _hold
        # 17-Nov-2026 (user: "already decided the schedule time - why is a rebuild going on?" - reports are rebuilt before
        # 07:30 IST): from 07:30 only a NEW day's data or a manual Rebuild starts a build; a DFS view republish, a reload
        # or an ST-MJ rebuild later in the day waits for the next morning's build
        _now = datetime.now(IST)
        if need and not requested and ok is not None and (_now.hour, _now.minute) >= (7, 30) and not ready > ok[0]:
            return {"up_to_date": ok[0].isoformat(), "after_0730": True}
        if not need:
            return {"up_to_date": ok[0].isoformat()}
        who = last[3] if requested else "schedule"
        if requested:
            cur.execute(f"DELETE FROM {T_META} WHERE BUILD_ID = %s", (last[4],))
    finally:
        conn.close()
    as_of = ready.isoformat()
    th = threading.Thread(target=_bg_build, args=(as_of, who), name="var-explorer-build", daemon=True)
    _thread["t"] = th
    th.start()
    return {"started": as_of, "by": who}


def _bg_build(as_of, who):
    try:
        r = build(as_of, who)
        print("variant explorer built: %s" % r, flush=True)
    except Exception as e:  # noqa: BLE001
        print("variant explorer build FAILED: %s" % e, flush=True)


# ══ API ═══════════════════════════════════════════════════════════════════════════════════════════════
@router.get("/meta")
def meta(refresh: int = 0, ctx: Ctx = Depends(require(VIEW))):
    m = _meta(bool(refresh))
    return {**m, "levels": [{"key": k, "label": v[0], "tier": v[3]} for k, v in LEVELS.items()],
            "presets": PRESETS, "windows": [{"key": w, "label": WIN_LABEL[w]} for w in WINDOWS],
            "can": {"export": ctx.can(EXPORT), "rebuild": ctx.can(ADMIN)}}


class NodesReq(BaseModel):
    path: list[dict] = []          # [{level, value}] - the node being expanded, root first
    level: str                     # the level to list under it
    filters: dict = {}             # {level: [values]} - slicers, applied everywhere
    window: str = "MTD"
    sort: str | None = None        # a measure key, or 'label'
    desc: bool = True
    limit: int = 200
    offset: int = 0


def _col(level):
    if level not in LEVELS:
        raise HTTPException(422, f"Unknown level '{level}'.")
    return LEVELS[level]


def _where(path, filters):
    conds, params, tier = [], [], 0
    for p in path:
        lab, col, _lc, t = _col(str(p.get("level")))
        tier = max(tier, t)
        v = p.get("value")
        if v is None or v == "(blank)":
            conds.append(f"({col} IS NULL OR TO_VARCHAR({col}) = '')")
        else:
            conds.append(f"TO_VARCHAR({col}) = %s")
            params.append(str(v))
    for k, vals in (filters or {}).items():
        if not vals:
            continue
        _lab, col, _lc, t = _col(str(k))
        tier = max(tier, t)
        vals = [str(x) for x in vals][:2000]
        real = [x for x in vals if x != "(blank)"]
        parts = []
        if real:
            parts.append(f"TO_VARCHAR({col}) IN ({', '.join(['%s'] * len(real))})")
            params.extend(real)
        if len(real) < len(vals):
            parts.append(f"({col} IS NULL OR TO_VARCHAR({col}) = '')")
        conds.append("(" + " OR ".join(parts) + ")")
    return conds, params, tier


def _measure_sql(window):
    if window not in WINDOWS:
        raise HTTPException(422, "Window must be one of " + ", ".join(WINDOWS))
    sel = [f"SUM({window}_{m}) AS {m}" for m, _ in WIN_MEAS]
    if window != "L4W":
        sel.append("SUM(L4W_SALE_Q) AS L4W_SALE_Q")
    sel += [f"SUM({m}) AS {m}" for m, _ in FLAT_MEAS] + [f"SUM({c}) AS {c}" for c in COUNTS]
    keys = [m for m, _ in WIN_MEAS] + (["L4W_SALE_Q"] if window != "L4W" else []) + [m for m, _ in FLAT_MEAS] + COUNTS
    return sel, keys


@router.post("/nodes")
def nodes(req: NodesReq, ctx: Ctx = Depends(require(VIEW))):
    """The children of one node at `level`, plus the node's own total (GROUPING SETS: one query)."""
    m = _meta()
    if not m["ready"]:
        raise HTTPException(409, "The Variant Explorer summary has not been built yet. A MIS admin can build it now.")
    _lab, col, lab_col, ltier = _col(req.level)
    conds, params, tier = _where(req.path, req.filters)
    tier = max(tier, ltier)
    sel, keys = _measure_sql(req.window)
    limit = max(1, min(int(req.limit or 200), 1000))
    offset = max(0, int(req.offset or 0))
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    kexpr = f"NVL(NULLIF(TO_VARCHAR({col}), ''), '(blank)')"
    lexpr = f"ANY_VALUE({lab_col})" if lab_col else "NULL"
    sort = req.sort if req.sort in keys else ("SALE_V" if req.sort != "label" else "label")
    order = (f"K {'DESC' if req.desc else 'ASC'}" if sort == "label"
             else f"{sort} {'DESC' if req.desc else 'ASC'} NULLS LAST, K")
    sql = (f"WITH g AS (SELECT GROUPING({kexpr}) AS G, {kexpr} AS K, {lexpr} AS L, COUNT(*) AS N_ROWS, {', '.join(sel)}"
           f" FROM {TABLES[tier]}{where} GROUP BY GROUPING SETS (({kexpr}), ()))"
           f" SELECT * FROM g ORDER BY G DESC, {order} LIMIT {limit + 2} OFFSET {offset if offset == 0 else offset + 1}")
    ck = json.dumps(["n", m["ready"]["build_id"], req.model_dump()], sort_keys=True, default=str)

    def run():
        t0 = time.time()
        names, rows = _read(sql, params)
        recs = [dict(zip(names, r)) for r in rows]
        total = next((r for r in recs if r["G"] == 1), None)
        kids = [r for r in recs if r["G"] == 0]
        more = len(kids) > limit
        kids = kids[:limit]

        def pack(r):
            return {"value": r["K"], "label": r["L"], "values": {k: _num(r.get(k)) for k in keys}}
        return {"level": req.level, "total": pack(total)["values"] if total else None, "rows": [pack(r) for r in kids],
                "more": more, "offset": offset, "table": TABLES[tier].split(".")[-1], "ms": int((time.time() - t0) * 1000)}
    out = dict(_cached(ck, run))
    out["asOf"] = m["ready"]["as_of"]
    return out


def _num(v):
    if v is None:
        return None
    try:
        f = float(v)
        return int(f) if f.is_integer() else round(f, 2)
    except (TypeError, ValueError):
        return v


class ValuesReq(BaseModel):
    level: str
    filters: dict = {}
    q: str | None = None


@router.post("/values")
def values(req: ValuesReq, ctx: Ctx = Depends(require(VIEW))):
    """Slicer values for one level, narrowed by the other slicers (largest sale first)."""
    m = _meta()
    if not m["ready"]:
        raise HTTPException(409, "The Variant Explorer summary has not been built yet.")
    _lab, col, lab_col, ltier = _col(req.level)
    others = {k: v for k, v in (req.filters or {}).items() if k != req.level}
    conds, params, tier = _where([], others)
    tier = max(tier, ltier)
    if req.q:
        q = f"%{req.q.strip().upper()}%"
        conds.append(f"(UPPER(TO_VARCHAR({col})) LIKE %s" + (f" OR UPPER({lab_col}) LIKE %s)" if lab_col else ")"))
        params += [q, q] if lab_col else [q]
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    kexpr = f"NVL(NULLIF(TO_VARCHAR({col}), ''), '(blank)')"
    sql = (f"SELECT {kexpr} AS K, {('ANY_VALUE(' + lab_col + ')') if lab_col else 'NULL'} AS L FROM {TABLES[tier]}{where}"
           f" GROUP BY 1 ORDER BY SUM(MTD_SALE_V) DESC NULLS LAST, 1 LIMIT 500")
    ck = json.dumps(["v", m["ready"]["build_id"], req.model_dump()], sort_keys=True, default=str)
    return _cached(ck, lambda: {"values": [{"value": r[0], "label": r[1]} for r in _read(sql, params)[1]]})


class SearchReq(BaseModel):
    q: str


@router.post("/search")
def search(req: SearchReq, ctx: Ctx = Depends(require(VIEW))):
    """Jump-to: stores, maj-cats, vendors, generic articles and variants matching the text (up to 30)."""
    m = _meta()
    if not m["ready"]:
        raise HTTPException(409, "The Variant Explorer summary has not been built yet.")
    q = (req.q or "").strip().upper()
    if len(q) < 2:
        return {"results": []}
    like = f"%{q}%"
    parts = [("ST", T_TOP, "ST_CD", "ST_NM"), ("MAJ_CAT", T_TOP, "MAJ_CAT", None), ("SUB_DIV", T_TOP, "SUB_DIV", None),
             ("VENDOR", T_GEN, "VENDOR_NAME", None), ("GEN_ART", T_GEN, "GEN_ART_NUMBER", "GEN_ART_DESC")]
    if q.isdigit() and len(q) >= 6:
        parts.append(("VARIANT", T_VAR, "ARTICLE_NUMBER", "ARTICLE_DESC"))
    sqls, params = [], []
    for lvl, tbl, col, lab in parts:
        cond = f"UPPER(TO_VARCHAR({col})) LIKE %s" + (f" OR UPPER({lab}) LIKE %s" if lab else "")
        params += [like, like] if lab else [like]
        sqls.append(f"(SELECT '{lvl}' AS LV, TO_VARCHAR({col}) AS K, {('ANY_VALUE(' + lab + ')') if lab else 'NULL'} AS L,"
                    f" SUM(MTD_SALE_V) AS S FROM {tbl} WHERE {cond} GROUP BY 2 ORDER BY S DESC NULLS LAST LIMIT 8)")
    sql = " UNION ALL ".join(sqls)
    ck = json.dumps(["s", m["ready"]["build_id"], q])
    rows = _cached(ck, lambda: _read(sql, params)[1])
    return {"results": [{"level": r[0], "levelLabel": LEVELS[r[0]][0], "value": r[1], "label": r[2]} for r in rows][:30]}


@router.post("/rebuild")
def rebuild(ctx: Ctx = Depends(require(ADMIN))):
    """Ask the worker to rebuild now (it picks the request up within a minute)."""
    conn = _connect(compute=False)
    try:
        cur = conn.cursor()
        _ensure_meta(cur)
        cur.execute(f"SELECT STATUS FROM {T_META} ORDER BY BUILD_ID DESC LIMIT 1")
        r = cur.fetchone()
        if r and r[0] in ("BUILDING", "REQUESTED"):
            return {"queued": False, "status": r[0]}
        cur.execute(f"INSERT INTO {T_META} (STATUS, REQUESTED_BY, STARTED_AT, HOST) SELECT 'REQUESTED', %s, {NOW_IST}, %s",
                    (ctx.emp_code, HOST))
    finally:
        conn.close()
    with db.tx() as c:
        c.execute("select 1 from ops.job_request where job_code = %s and claimed_at is null", (JOB,))
        if not c.fetchone():
            c.execute("insert into ops.job_request (job_code, requested_by) values (%s, %s)", (JOB, ctx.user_id))
    _META_CACHE["val"] = None
    return {"queued": True}


class ExportReq(BaseModel):
    title: str = "Variant Explorer"
    subtitle: str = ""
    columns: list[dict]            # [{key, label, fmt}] - the first column is the tree label
    rows: list[dict]               # [{depth, label, values: {key: v}}] - as shown, in order


@router.post("/export")
def export(req: ExportReq, ctx: Ctx = Depends(require(EXPORT))):
    """The tree as on screen, as an Excel outline (rows grouped by depth, so Excel's +/- expands them)."""
    import xlsxwriter
    if len(req.rows) > 100_000:
        raise HTTPException(422, "Too many rows to export - collapse some of the tree first.")
    buf = io.BytesIO()
    # 08-Dec-2026 security: strings_to_formulas off - a text value starting with "=" is written as text
    wb = xlsxwriter.Workbook(buf, {"in_memory": True, "strings_to_formulas": False})
    ws = wb.add_worksheet("Explorer")
    hdr = wb.add_format({"bold": True, "bg_color": "#0f2747", "font_color": "#ffffff", "border": 1})
    fmts = {"int": wb.add_format({"num_format": "#,##0"}), "dec": wb.add_format({"num_format": "#,##0.00"}),
            "pct": wb.add_format({"num_format": "0.0%"}), "text": None}
    bold = wb.add_format({"bold": True})
    ws.write(0, 0, req.title, wb.add_format({"bold": True, "font_size": 14}))
    ws.write(1, 0, req.subtitle)
    cols = req.columns
    for j, c in enumerate(cols):
        ws.write(3, j, c.get("label") or c.get("key"), hdr)
    ws.set_column(0, 0, 48)
    ws.set_column(1, max(1, len(cols) - 1), 14)
    ws.outline_settings(True, False, True, False)
    for i, r in enumerate(req.rows):
        row = 4 + i
        depth = max(0, min(int(r.get("depth") or 0), 7))
        ws.set_row(row, None, bold if depth == 0 else None, {"level": depth})
        ws.write(row, 0, ("    " * depth) + str(r.get("label") or ""))
        vals = r.get("values") or {}
        for j, c in enumerate(cols[1:], start=1):
            v = vals.get(c.get("key"))
            if v is None or v == "":
                continue
            f = fmts.get(c.get("fmt") or "int")
            if isinstance(v, (int, float)):
                ws.write_number(row, j, v, f)
            else:
                ws.write(row, j, v)
    ws.freeze_panes(4, 1)
    wb.close()
    name = "VARIANT_EXPLORER_%s.xlsx" % datetime.now(IST).strftime("%Y%m%d_%H%M")
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})
