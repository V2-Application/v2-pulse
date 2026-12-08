"""Pulse Mart: Postgres copies of the BI datasets, so opening or filtering a dashboard does not run on a
Snowflake warehouse.

How the copies stay current (worker job mart_sync, every 5 minutes, in a background thread):
  1. Change check, free: SYSTEM$LAST_CHANGE_COMMIT_TIME for every source, in a session whose warehouse
     does not exist, so a statement that would need compute fails instead of waking one.
  2. Only datasets whose source changed are reloaded, all in one warehouse session per pass:
       * with a date column, rows are reconciled per date (count + HASH_AGG in Snowflake against what is
         stored here) and only dates that differ are pulled. In the day only the newest restate_days are
         re-checked, so days already copied (everything up to yesterday) stay saved and are not read
         again; every date is re-verified once a night.
       * a snapshot dataset too big to keep whole keeps only its newest dates (a window); a query that
         reaches further back is answered by Snowflake.
       * without a date column: whole-view count + HASH_AGG, reloaded only when that moved.
     A live source is reloaded at most every live_min_minutes; in the day only datasets someone opened
     recently are reloaded, the rest catch up at night.
  3. Serving is earned on real traffic: until a dataset serves, each fresh Snowflake answer is replayed
     on the copy in the background and compared (mart.shadow_check). With auto_serve on, a dataset starts
     serving after shadow_min_checks matching answers and none that differ. A copy that has fallen more
     than stale_minutes behind its source, or a query that fails on it, goes back to Snowflake, so a user
     never sees an error or old data because of this layer.

Other report SQL (masters, table reports) still runs on Snowflake, but its cache key carries the change
tokens of the objects it reads (versions_for), so a cached answer lives until the data really changes.
"""
import hashlib
import json
import re
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import psycopg
from psycopg_pool import PoolTimeout

from .. import db
from ..config import settings
from ..links import local_result

IST = timezone(timedelta(hours=5, minutes=30))
NO_WAREHOUSE = "PULSE_MART_NO_WAREHOUSE"     # does not exist on purpose: a metadata-only session
OBJ_RX = re.compile(r'\bV2RETAIL\s*\.\s*"?([A-Z0-9_$]+)"?\s*\.\s*"?([A-Z0-9_$]+)"?', re.I)
DAY_RX = re.compile(r"\b(CURRENT_DATE)\b", re.I)
HOUR_RX = re.compile(r"\b(CURRENT_TIMESTAMP|SYSDATE|GETDATE|LOCALTIMESTAMP|SYSTIMESTAMP)\b", re.I)
REF_RX = re.compile(r'\b(?:from|join)\s+((?:"?[A-Z0-9_$]+"?\s*\.\s*){0,2}"?[A-Z0-9_$]+"?)', re.I)
# 12-Nov-2026: words in view comments ("-- data from the ...") and CTE names were read as objects, and every
# one cost two failed GET_DDL calls. Comments and string literals are removed before looking for references.
# Quoted identifiers are matched first and kept, so an apostrophe inside one ("FATHER'S NAME") is not a string.
SQL_NOISE = re.compile(r'"(?:[^"]|"")*"|--[^\n]*|/\*.*?\*/|' + r"'(?:[^'\\]|\\.|'')*'", re.S)


def _strip_noise(sql: str) -> str:
    return SQL_NOISE.sub(lambda m: m.group(0) if m.group(0).startswith('"') else " ", sql)


CTE_RX = re.compile(r'(?:\bwith\s+(?:recursive\s+)?|,)\s*"?([A-Z0-9_$]+)"?\s*(?:\([^()]*\)\s*)?as\s*\(', re.I)
RETRY_FAILED_MIN = 60        # a source whose change check failed (missing, no table versions) is asked hourly
_NO_DDL: dict = {}           # objects GET_DDL could not see today: {name: IST date}
CODE = re.compile(r"^[a-z][a-z0-9_]{0,40}$")
COLNAME = re.compile(r"^[A-Z_][A-Z0-9_]*$")
SOURCE = re.compile(r"^V2RETAIL\.[A-Z0-9_]+\.[A-Z0-9_]+$")
DEFAULTS = {"sync": "on", "serve": "on", "auto_serve": "on", "shadow_min_checks": "10", "max_rows": "25000000",
            "window_max_rows": "10000000", "restate_days": "7", "live_min_minutes": "15", "offhours_min_minutes": "60",
            "daytime_usage_days": "1", "stale_minutes": "45", "first_load_daytime_max_rows": "2000000",
            "run_budget_minutes": "20", "replay": "on", "replay_hours": "6", "replay_per_dataset": "12",
            "replay_max_queries": "120", "morning_refresh_at": "06:00", "quiet_from": "22:00",
            "morning_lanes": "4", "day_lanes": "3", "day_big_rows": "2000000", "day_big_minutes": "120",
            "daytime_usage_hours": "2", "morning_usage_days": "7",
            # 23-Nov-2026 (user asked): datasets never copied - they stay on Snowflake as before. Comma list.
            # The inv_loc_fmt* copies (9-21M rows) never earned serving yet took ~20 min of every pass.
            "skip_codes": "inv_loc_fmt,inv_loc_fmt_art,inv_loc_fmt_rows"}

# 30-Nov-2026: the 8 snapshot-backed datasets were skipped this morning, then put back in the Mart at the user's request
# ("keep it in mart and optimise always"). Their churn is now handled at the source: PULSE.SP_SNAP_REFRESH_ALL only
# replaces a snapshot when its data changed (time-only columns ignored), and copies are UNLOGGED (below).
ALWAYS_SKIP: set = set()


def _skip_codes() -> set:
    return {c.strip() for c in (setting_map().get("skip_codes") or "").split(",") if c.strip()} | ALWAYS_SKIP


class MartError(Exception):
    pass


# ---------------------------------------------------------------- settings, definitions, state
_cache: dict = {"settings": (0.0, {}), "state": {}}


def setting_map() -> dict:
    at, vals = _cache["settings"]
    if time.time() - at < 30:
        return vals
    out = dict(DEFAULTS)
    try:
        with db.tx() as cur:
            cur.execute("select key, value from mart.setting")
            out.update({r["key"]: r["value"] for r in cur.fetchall()})
    except Exception:  # noqa: BLE001 - schema not migrated yet: everything off
        out.update({"sync": "off", "serve": "off"})
    _cache["settings"] = (time.time(), out)
    return out


def _on(key: str) -> bool:
    return setting_map().get(key) == "on"


def _num(key: str) -> int:
    try:
        return int(setting_map().get(key) or DEFAULTS[key])
    except ValueError:
        return int(DEFAULTS[key])


def used_columns(d: dict) -> list[str]:
    cols = {x["col"] for x in d["dimensions"]} | {x["col"] for x in d["measures"] if x.get("col")}
    if d.get("scope_column"):
        cols.add(d["scope_column"])
    return sorted(c for c in cols if COLNAME.match(c or ""))


def date_column(d: dict) -> str | None:
    """The reconcile key: the snapshot field, else the first field with a time grain."""
    dims = {x["key"]: x for x in d["dimensions"]}
    if d.get("snapshot_dim") and d["snapshot_dim"] in dims:
        return dims[d["snapshot_dim"]]["col"]
    for x in d["dimensions"]:
        if x.get("grain"):
            return x["col"]
    return None


def def_hash(d: dict) -> str:
    """Everything about a dataset definition that changes what its copy must hold."""
    src = json.dumps([d["source_object"].upper(), used_columns(d), date_column(d), d.get("snapshot_dim"),
                      d.get("scope_column")], sort_keys=True)
    return hashlib.sha256(src.encode()).hexdigest()[:16]


def state(code: str) -> dict | None:
    hit = _cache["state"].get(code)
    if hit and time.time() - hit[0] < 20:
        return hit[1]
    try:
        with db.tx() as cur:
            cur.execute("select * from mart.dataset where code = %s", (code,))
            st = cur.fetchone()
    except Exception:  # noqa: BLE001
        st = None
    _cache["state"][code] = (time.time(), st)
    return st


def _forget(code: str):
    _cache["state"].pop(code, None)


def _usable(d: dict, st: dict | None) -> bool:
    return bool(st and st["mode"] == "mart" and st["table_name"] and st["def_hash"] == def_hash(d))


def _current(st: dict) -> bool:
    """The change check ran recently and the copy is not too far behind its source."""
    now = datetime.now(timezone.utc)
    if not st.get("checked_at") or st["checked_at"] < now - timedelta(minutes=30):
        return False      # the sync job is not running: we cannot vouch for the copy
    if st.get("source_version") is not None and st["source_version"] == st.get("loaded_version"):
        return True
    stale = _num("stale_minutes")
    if _big(st):                      # refreshed every day_big_minutes by design (see _due), so serve it that long
        stale = max(stale, _num("day_big_minutes") + _num("live_min_minutes"))
    return st.get("loaded_at") is not None and st["loaded_at"] > now - timedelta(minutes=stale)


def _big(st: dict) -> bool:
    """18-Nov-2026 (user chose 2-hourly): a copy this large refreshes at most every day_big_minutes in the day and
    is rebuilt only in the quiet hours or the morning refresh. Reloading the 2-20M-row copies every 15 minutes
    held up ~185 small dashboards per pass, which then went stale and fell back to Snowflake."""
    return (st.get("rows") or 0) > _num("day_big_rows")


def serving(d: dict) -> dict | None:
    """The copy to answer this dataset from, or None to use Snowflake as before."""
    if not _on("serve") or d["code"] in _skip_codes():
        return None
    st = state(d["code"])
    if not _usable(d, st) or not st["serve"] or not _current(st):
        return None
    return st


def target(st: dict) -> dict:
    """What bi.build_query needs to write Postgres SQL against a copy."""
    return {"table": 'mart."%s"' % st["table_name"], "types": {c["name"]: c["pg_type"] for c in (st["columns"] or [])},
            "window_from": st.get("window_from")}


# ---------------------------------------------------------------- answering from the copy
def run(code: str, sql: str, binds: dict, key_parts, user_id, st: dict) -> dict:
    """Engine SQL on the copy, through the shared result cache. Raises MartError on any failure."""
    key = hashlib.sha256(json.dumps(["mart", code, key_parts, st["loaded_version"], str(st["loaded_at"])],
                                    sort_keys=True, default=str).encode()).hexdigest()
    try:
        with db.tx() as cur:
            cur.execute("select result from data.query_cache where key = %s and expires_at > now()", (key,))
            hit = cur.fetchone()
        if hit:
            _log(user_id, code, key_parts, len(hit["result"]["rows"]), 0, True)
            return {**local_result(hit["result"]), "as_of": _iso(st["loaded_at"]), "cache_hit": True}
        t0 = time.perf_counter()
        columns, rows = pg_query(sql, binds)
        ms = int((time.perf_counter() - t0) * 1000)
        result = {"columns": columns, "rows": rows}
        with db.tx() as cur:
            cur.execute("insert into data.query_cache (key, result, created_at, expires_at) values (%s,%s,now(),"
                        " now() + interval '24 hours') on conflict (key) do update set result = excluded.result,"
                        " created_at = excluded.created_at, expires_at = excluded.expires_at", (key, json.dumps(result)))
        _log(user_id, code, key_parts, len(rows), ms, False)
        return {**local_result(result), "as_of": _iso(st["loaded_at"]), "cache_hit": False}
    except PoolTimeout as e:
        # Busy, not broken: Snowflake answers this click, and the dataset keeps serving.
        raise MartError("busy: " + str(e)) from e
    except Exception as e:  # noqa: BLE001
        _query_failed(code, str(e)[:300])
        raise MartError(str(e)) from e


def pg_query(sql: str, binds: dict, wait: float | None = None):
    """Runs on db.query_pool(), never on the app pool, so slow dashboards cannot block sign-in or pages."""
    with db.qtx(wait) as cur:
        cur.execute("set local statement_timeout = '90s'")
        cur.execute("set local timezone = 'GMT'")
        cur.execute("set local max_parallel_workers_per_gather = 4")
        cur.execute(sql, binds)
        names = [c.name for c in cur.description]
        rows = [[_jsonable(r[n]) for n in names] for r in cur.fetchall()]
    return [n.lower() for n in names], rows


def _jsonable(v):
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, bytes):
        return v.hex()
    return v


def _iso(v):
    return v.isoformat() if isinstance(v, datetime) else v


def _log(user_id, code, key_parts, rows, ms, hit):
    try:
        with db.tx() as cur:
            cur.execute("insert into data.query_log (user_id, query_code, params, rows, ms, cache_hit, sf_query_id, error)"
                        " values (%s,%s,%s,%s,%s,%s,null,null)",
                        (user_id, "mart:" + code, json.dumps({"key": key_parts}, default=str), rows, ms, hit))
    except Exception:  # noqa: BLE001 - logging never fails a report
        pass


def _query_failed(code: str, msg: str):
    """Three failed queries within an hour stop serving the dataset until an admin turns it back on."""
    try:
        with db.tx() as cur:
            cur.execute("insert into mart.load_run (code, kind, status, message, finished_at) values (%s,'query','failed',%s,now())",
                        (code, msg))
            cur.execute("select count(*) n from mart.load_run where code = %s and kind = 'query' and status = 'failed'"
                        " and started_at > now() - interval '1 hour'", (code,))
            if cur.fetchone()["n"] >= 3:
                cur.execute("update mart.dataset set serve = false, last_error = %s where code = %s",
                            ("serving stopped after 3 failed queries: " + msg, code))
    except Exception:  # noqa: BLE001
        pass
    _forget(code)


# ---------------------------------------------------------------- shadow checks
_shadow_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="mart-shadow")
_shadow_slots = threading.BoundedSemaphore(8)


def shadow(d: dict, sf_result: dict, limit: int, build):
    """Replay a fresh Snowflake answer on the copy in the background and record whether they agree.
    build() returns (sql, binds) for Postgres. Never raises and never delays the request."""
    try:
        if sf_result.get("cache_hit"):
            return
        st = state(d["code"])
        if not _usable(d, st) or st["serve"] or not _current(st) or st["source_version"] != st["loaded_version"]:
            return
        if not _shadow_slots.acquire(blocking=False):
            return
    except Exception:  # noqa: BLE001
        return

    def job():
        try:
            built = build(st)
            if built is None:
                return
            sql, binds = built
            t0 = time.perf_counter()
            cols, rows = pg_query(sql, binds)
            ms = int((time.perf_counter() - t0) * 1000)
            verdict, detail = compare(sf_result["columns"], sf_result["rows"], cols, rows,
                                      truncated=len(sf_result["rows"]) >= limit)
            if verdict == "mismatch" and _source_moved(d["source_object"], st["loaded_version"]):
                verdict, detail = "inconclusive", "the source changed after the copy was loaded; " + (detail or "")
            with db.tx() as cur:
                cur.execute("insert into mart.shadow_check (code, verdict, pg_ms, detail) values (%s,%s,%s,%s)",
                            (d["code"], verdict, ms, detail))
            if verdict == "ok":
                _maybe_auto_serve(d["code"])
        except PoolTimeout:
            pass                       # dashboards are busy; a later click is checked instead
        except Exception as e:  # noqa: BLE001
            try:
                with db.tx() as cur:
                    cur.execute("insert into mart.shadow_check (code, verdict, detail) values (%s,'error',%s)",
                                (d["code"], str(e)[:500]))
            except Exception:  # noqa: BLE001
                pass
        finally:
            _shadow_slots.release()

    try:
        _shadow_pool.submit(job)
    except Exception:  # noqa: BLE001
        _shadow_slots.release()


_meta = {"conn": None, "lock": threading.Lock()}


def _source_moved(source: str, loaded_version: str | None) -> bool:
    """Ask Snowflake (no warehouse) whether the source changed since the copy was taken: a live source can
    move between the change check and a user's query, and that must not count against the copy."""
    if not loaded_version:
        return True
    with _meta["lock"]:
        try:
            if _meta["conn"] is None or _meta["conn"].is_closed():
                _meta["conn"] = _connect(metadata_only=True)
            got = lcct_many(_meta["conn"], [source.upper()]).get(source.upper(), (None, None))[0]
        except Exception:  # noqa: BLE001
            _meta["conn"] = None
            return True
    return got is None or got != loaded_version.split("@")[0]


def _norm(v):
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, float)):
        return float(v)
    return str(v)


def _close(a, b) -> bool:
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) <= max(1e-6, 1e-5 * max(abs(a), abs(b)))
    return a == b


def compare(sf_cols, sf_rows, pg_cols, pg_rows, truncated=False) -> tuple[str, str | None]:
    """'ok' | 'mismatch' | 'inconclusive' (a truncated result, where rows tied at the cut-off may differ)."""
    sc = [c.lower() for c in sf_cols]
    if not sf_rows and not pg_rows:
        return "ok", None        # both empty (the gateway reports no columns for an empty answer)
    if [c.lower() for c in pg_cols] != sc:
        return "mismatch", "columns differ: %s vs %s" % (sc, pg_cols)
    if len(sf_rows) != len(pg_rows):
        return ("inconclusive" if truncated else "mismatch"), "rows %d vs %d" % (len(sf_rows), len(pg_rows))
    key = lambda r: json.dumps(r, default=str)  # noqa: E731
    a = sorted(([_norm(v) for v in r] for r in sf_rows), key=key)
    b = sorted(([_norm(v) for v in r] for r in pg_rows), key=key)
    for ra, rb in zip(a, b):
        if not all(_close(x, y) for x, y in zip(ra, rb)):
            return ("inconclusive" if truncated else "mismatch"), ("first difference: %s vs %s" % (ra, rb))[:500]
    return "ok", None


def _maybe_auto_serve(code: str):
    if not _on("auto_serve"):
        return
    with db.tx() as cur:
        cur.execute("select count(*) filter (where verdict = 'ok') ok, count(*) filter (where verdict in ('mismatch','error')) bad"
                    " from mart.shadow_check where code = %s and ts > now() - interval '7 days'", (code,))
        r = cur.fetchone()
        if r["bad"] == 0 and r["ok"] >= _num("shadow_min_checks"):
            cur.execute("update mart.dataset set serve = true, note = concat_ws(' | ', note, %s::text) where code = %s and not serve"
                        " and mode = 'mart'", ("serving since %s (%d matching checks)" % (
                            datetime.now(IST).strftime("%d-%b %H:%M"), r["ok"]), code))
    _forget(code)


# ---------------------------------------------------------------- change tokens for other report SQL
def versions_for(sql: str) -> dict | None:
    """Change tokens of every V2RETAIL object the SQL reads, or None when any is unknown or stale (the
    caller then caches by time, exactly as before). Objects not yet tracked are registered."""
    names = sorted({"V2RETAIL.%s.%s" % (s.upper(), o.upper()) for s, o in OBJ_RX.findall(sql or "")})
    if not names or not _on("sync"):
        return None
    for ref in REF_RX.findall(sql):
        parts = [p.strip().strip('"').upper() for p in ref.split(".")]
        if len(parts) != 3 or parts[0] != "V2RETAIL":
            return None              # a CTE, table function or partly named object: we cannot vouch for it
    try:
        with db.tx() as cur:
            cur.execute("insert into mart.source_object (name) select unnest(%s::text[]) on conflict (name) do update"
                        " set last_used = now() where mart.source_object.last_used < now() - interval '1 hour'", (names,))
            cur.execute("select name, version, checked_at from mart.source_object where name = any(%s)", (names,))
            got = {r["name"]: r for r in cur.fetchall()}
    except Exception:  # noqa: BLE001
        return None
    # 24-Nov-2026: 15 -> 30 min. A full change-check pass over ~2,800 objects takes up to ~15 min, so tokens were
    # often just past 15 min and clicks fell back to the short time cache (dashboards re-ran 20-30x a day).
    fresh = datetime.now(timezone.utc) - timedelta(minutes=30)
    out = {}
    for n in names:
        r = got.get(n)
        if not r or not r["version"] or not r["checked_at"] or r["checked_at"] < fresh:
            return None
        out[n] = r["version"]
    now_ist = datetime.now(IST)
    if HOUR_RX.search(sql):            # the statement itself reads the clock
        out["@"] = now_ist.strftime("%Y-%m-%dT%H")
    elif DAY_RX.search(sql):
        out["@"] = now_ist.strftime("%Y-%m-%d")
    return out


# ---------------------------------------------------------------- sync job
_thread: dict = {"t": None}
_pass: dict = {"slot": None}     # slot of the last pass, to know which pass is the first of a new slot


def tick() -> dict:
    """Worker job: start a pass in a background thread and return at once (the worker runs jobs one by
    one, so a long first copy must not hold up the other jobs)."""
    if not _on("sync"):
        return {"skipped": "sync is off"}
    t = _thread["t"]
    if t is not None and t.is_alive():
        return {"running": True}
    t = threading.Thread(target=_sync_safe, name="mart-sync", daemon=True)
    _thread["t"] = t
    t.start()
    return {"started": True}


def _sync_safe():
    try:
        with psycopg.connect(settings().database_url, autocommit=True) as lock:
            if not lock.execute("select pg_try_advisory_lock(1835102836)").fetchone()[0]:   # 'mart'
                return
            try:
                if not _started["checked"]:
                    _started["checked"] = True
                    try:
                        n = reset_emptied_copies()
                        if n:
                            print("%s mart_sync reset %d emptied copies (crash?)" % (datetime.now().isoformat(timespec="seconds"), n), flush=True)
                    except Exception:  # noqa: BLE001 - never let the check stop the copies
                        traceback.print_exc()
                while True:
                    out = sync()
                    if _quiet():
                        try:
                            conv = convert_logged_copies()
                            if conv:
                                out["unlogged"] = conv
                        except Exception:  # noqa: BLE001
                            traceback.print_exc()
                    print("%s mart_sync %s" % (datetime.now().isoformat(timespec="seconds"),
                                               json.dumps(out, default=str)[:600]), flush=True)
                    # The last quiet-hours pass waits for the morning refresh time and starts it on the dot,
                    # instead of up to 5 minutes later on the next worker tick.
                    wait = (_morning_cut() + timedelta(days=1) - datetime.now(timezone.utc)).total_seconds()
                    if not (_quiet() and 0 < wait <= 6 * 60):
                        break
                    time.sleep(wait + 1)
            finally:
                lock.execute("select pg_advisory_unlock(1835102836)")
    except Exception:  # noqa: BLE001
        traceback.print_exc()


_started = {"checked": False}


def reset_emptied_copies() -> int:
    """After a server or Postgres crash, UNLOGGED copies come back empty while mart.dataset still says they are loaded.
    Once per worker start: any copy recorded with rows but now empty is forgotten (served from Snowflake) and re-copied."""
    reset = 0
    # own autocommit connection: _owner() runs SET first, which opens a transaction (autocommit can't change after)
    with psycopg.connect(settings().database_owner_url, autocommit=True) as pg:
        rows = pg.execute("select code, table_name from mart.dataset where table_name is not null and coalesce(rows, 0) > 0").fetchall()
        for code, table in rows:
            try:
                if pg.execute('select exists (select 1 from mart."%s")' % table).fetchone()[0]:
                    continue
            except Exception:  # noqa: BLE001 - table missing: same treatment
                pass
            pg.execute("update mart.dataset set table_name = null, def_hash = null where code = %s", (code,))
            pg.execute("delete from mart.dataset_date where code = %s", (code,))
            _forget(code)
            reset += 1
    return reset


def convert_logged_copies(max_seconds: int = 240) -> list:
    """Quiet hours only: turn copies created before 30-Nov-2026 into UNLOGGED tables, smallest first, within max_seconds
    per pass. ALTER ... SET UNLOGGED rewrites the table and briefly locks it, so never during the day."""
    done, t0 = [], time.time()
    with psycopg.connect(settings().database_owner_url, autocommit=True) as pg:
        pg.execute("set lock_timeout = '5s'")
        tables = [r[0] for r in pg.execute(
            "select c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace"
            " where n.nspname = 'mart' and c.relkind = 'r' and c.relpersistence = 'p' and left(c.relname, 3) = 'ds_'"
            " order by pg_total_relation_size(c.oid)").fetchall()]
        for name in tables:
            if time.time() - t0 > max_seconds or not _quiet():
                break
            try:
                pg.execute('alter table mart."%s" set unlogged' % name)
                done.append(name)
            except Exception:  # noqa: BLE001 - busy (lock timeout): next pass
                pass
    return done


def _hm(key: str) -> tuple[int, int]:
    try:
        h, m = (int(x) for x in setting_map().get(key, DEFAULTS[key]).split(":"))
        return h, m
    except ValueError:
        h, m = (int(x) for x in DEFAULTS[key].split(":"))
        return h, m


def _morning_cut() -> datetime:
    """The latest morning refresh time (morning_refresh_at IST, 06:00 by default) that has passed."""
    now = datetime.now(IST)
    h, m = _hm("morning_refresh_at")
    cut = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if cut > now:
        cut -= timedelta(days=1)
    return cut.astimezone(timezone.utc)


def _quiet() -> bool:
    """quiet_from (22:00) to morning_refresh_at (06:00) IST: the schedulers and report builds are still
    writing, so copies are not refreshed; the 06:00 pass then refreshes everything once they are done."""
    now = datetime.now(IST)
    t = (now.hour, now.minute)
    start, end = _hm("quiet_from"), _hm("morning_refresh_at")
    return (t >= start or t < end) if start > end else (start <= t < end)


def _morning_pending(st: dict) -> bool:
    return st.get("full_check_at") is None or st["full_check_at"] < _morning_cut()


def _bulk_ok(st: dict) -> bool:
    """Big first copies run in the quiet hours or with the morning refresh (its first 3 hours), never mid-day."""
    in_morning = datetime.now(timezone.utc) - _morning_cut() < timedelta(hours=3)
    return _quiet() or (in_morning and _morning_pending(st))


def sync(sf_meta=None, sf_work=None, only: set | None = None) -> dict:
    """One pass. sf_meta must never need a warehouse; sf_work is opened only when a load is due. Both are
    injectable for tests; `only` limits the pass to some dataset codes."""
    started = time.time()
    with db.tx() as cur:
        cur.execute("select * from bi.dataset where status = 'live'")
        datasets = [d for d in cur.fetchall() if CODE.match(d["code"]) and SOURCE.match(d["source_object"].upper())
                    and (only is None or d["code"] in only) and d["code"] not in _skip_codes()]
        cur.execute("select split_part(query_code, ':', 2) code, max(ts) last from data.query_log"
                    " where ts > now() - interval '7 days' and (query_code like 'bi:%%' or query_code like 'mart:%%') group by 1")
        last_used = {r["code"]: r["last"] for r in cur.fetchall()}
        for d in datasets:
            cur.execute("insert into mart.dataset (code) values (%s) on conflict (code) do nothing", (d["code"],))
    meta = sf_meta or _connect(metadata_only=True)
    try:
        versions = check_versions(meta, {d["source_object"].upper() for d in datasets})
    finally:
        if sf_meta is None:
            meta.close()
    with db.tx() as cur:
        for d in datasets:
            cur.execute("update mart.dataset set source_version = %s, checked_at = now() where code = %s",
                        (versions.get(d["source_object"].upper()), d["code"]))
        cur.execute("select * from mart.dataset")
        states = {r["code"]: r for r in cur.fetchall()}
    for d in datasets:
        _forget(d["code"])
    # 20-Nov-2026 (user approved): with 428 datasets a pass had 200-400 due and never caught up, so the busy
    # dashboards went stale and fell back to Snowflake. Daytime copies now follow only dashboards opened in the
    # last daytime_usage_hours (was: the last day); the rest catch up on first open or in the morning refresh.
    recent = datetime.now(timezone.utc) - timedelta(hours=_num("daytime_usage_hours"))
    # Copies start only in the first pass of each live_min_minutes slot (:00/:15/:30/:45 IST), so PULSE_WH
    # wakes about 4 times an hour; the passes in between only run the free change check. Measured before
    # this: a load in almost every 5-minute pass kept the warehouse awake ~7.6 h a day for ~1.6 h of work.
    slot_now = _slot(datetime.now(timezone.utc), _num("live_min_minutes"))
    boundary = _pass["slot"] != slot_now
    _pass["slot"] = slot_now
    due = [d for d in datasets if _due(d, states[d["code"]], last_used.get(d["code"]), recent, boundary)]
    due.sort(key=lambda d: last_used.get(d["code"]) or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    loaded, failed, deferred = [], [], [0]
    todo = []
    for d in due:
        st = states[d["code"]]
        if not st["table_name"] and not _bulk_ok(st) and st["rows"] is not None \
                and st["rows"] > _num("first_load_daytime_max_rows"):
            deferred[0] += 1
            continue
        todo.append(d)
    # The morning refresh copies several datasets at once (morning_lanes, one Snowflake session each); the
    # server is idle at that hour. Daytime passes use day_lanes: one lane fell behind once ~290 datasets were
    # registered (18-Nov-2026: 189 due in a pass, 153 served copies over stale_minutes old), and a stale copy
    # sends every click back to Snowflake. Setting day_lanes to 1 restores the old one-at-a-time behaviour.
    in_morning = not _quiet() and datetime.now(timezone.utc) - _morning_cut() < timedelta(hours=3) \
        and any(_morning_pending(states[d["code"]]) for d in todo)
    want = _num("morning_lanes") if in_morning else _num("day_lanes")
    lanes = 1 if sf_work is not None else max(1, min(want, len(todo)))
    lock = threading.Lock()

    def one(d, conn):
        st = states[d["code"]]
        try:
            out = load(d, st, conn)
            with lock:
                loaded.append((d["code"], out.get("kind"), out.get("rows")))
        except Exception as e:  # noqa: BLE001 - one bad dataset must not stop the others
            traceback.print_exc()
            with lock:
                failed.append(d["code"])
            with db.tx() as cur:
                if "000604" in str(e) and not st["table_name"]:
                    # its fingerprint query alone ran out of time: too heavy to copy, and retrying every
                    # hour would keep the warehouse busy for nothing. Measured again daily (see _due).
                    cur.execute("update mart.dataset set mode = 'snowflake', serve = false, def_hash = %s,"
                                " note = 'stays on Snowflake: too slow to fingerprint', last_error = null"
                                " where code = %s", (def_hash(d), d["code"]))
                else:
                    cur.execute("update mart.dataset set mode = case when table_name is null then 'error' else mode end,"
                                " last_error = %s where code = %s", (str(e)[:500], d["code"]))
        _forget(d["code"])

    def lane():
        conn = None
        try:
            while True:
                with lock:
                    if not todo:
                        return
                    if time.time() - started > _num("run_budget_minutes") * 60:
                        deferred[0] += len(todo)        # the next pass carries on
                        todo.clear()
                        return
                    d = todo.pop(0)
                if conn is None:
                    conn = _connect(metadata_only=False)
                one(d, conn)
        finally:
            if conn is not None:
                conn.close()

    work = sf_work
    try:
        if lanes > 1:
            threads = [threading.Thread(target=lane, name="mart-lane-%d" % i, daemon=True) for i in range(lanes)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        else:
            for d in list(todo):
                if time.time() - started > _num("run_budget_minutes") * 60:
                    deferred[0] += 1
                    continue
                if work is None:
                    work = _connect(metadata_only=False)
                one(d, work)
        deferred = deferred[0]
        replayed = None
        if _on("replay") and not _quiet() and (boundary or work is not None) and time.time() - started < _num("run_budget_minutes") * 60:
            cands = _replay_candidates({d["code"]: d for d in datasets})
            if cands:
                if work is None:
                    work = _connect(metadata_only=False)
                replayed = replay(cands, work)
    finally:
        if work is not None and sf_work is None:
            work.close()
    if only is None:
        _cleanup({d["code"] for d in datasets})
    return {"datasets": len(datasets), "due": len(due), "loaded": loaded[:25], "deferred": deferred, "failed": failed,
            "replayed": replayed, "lanes": lanes, "boundary": boundary, "seconds": round(time.time() - started, 1)}


# ---------------------------------------------------------------- replay checks
def _replay_candidates(by_code: dict) -> list[dict]:
    """Copies still earning their switch: current, no failed check, short of shadow_min_checks, and not
    replayed in the last replay_hours. Busiest first."""
    with db.tx() as cur:
        cur.execute("select m.code from mart.dataset m where m.mode = 'mart' and not m.serve and m.table_name is not null"
                    " and m.loaded_version is not distinct from m.source_version and m.source_version is not null"
                    " and m.checked_at > now() - interval '10 minutes'"
                    " and not exists (select 1 from mart.shadow_check s where s.code = m.code and s.ts > now() - interval '7 days'"
                    "   and s.verdict in ('mismatch','error'))"
                    " and (select count(*) from mart.shadow_check s where s.code = m.code and s.ts > now() - interval '7 days'"
                    "   and s.verdict = 'ok') < %s"
                    " and not exists (select 1 from mart.shadow_check s where s.code = m.code and s.detail like 'replay%%'"
                    "   and s.ts > now() - make_interval(hours => %s))"
                    " order by (select count(*) from data.query_log l where l.query_code in ('bi:' || m.code, 'mart:' || m.code)"
                    "   and l.ts > now() - interval '7 days') desc",
                    (_num("shadow_min_checks"), _num("replay_hours")))
        codes = [r["code"] for r in cur.fetchall()]
    return [by_code[c] for c in codes if c in by_code]


def replay(datasets: list[dict], sf, per_dataset: int | None = None, total: int | None = None) -> dict:
    """Run recent real queries of each dataset fresh on Snowflake and on its copy and record the verdicts
    as shadow checks (detail 'replay'), so a dataset nobody happens to open still earns or fails its switch.
    Queries that no longer run on Snowflake (an old definition) are skipped, not counted."""
    from types import SimpleNamespace
    from ..db import Scope
    from ..modules import bi
    from . import snowflake as sfq
    per_dataset = per_dataset or _num("replay_per_dataset")
    total = total or _num("replay_max_queries")
    ran, out = 0, {}
    for d in datasets:
        if ran >= total:
            break
        st = state(d["code"])
        if not _usable(d, st):
            continue
        with db.tx() as cur:
            cur.execute("select distinct on (params::text) params from data.query_log where query_code in (%s, %s)"
                        " and error is null and ts > now() - interval '7 days' order by params::text, ts desc limit 200",
                        ("bi:" + d["code"], "mart:" + d["code"]))
            keys = [r["params"].get("key") for r in cur.fetchall()]
        keys = [k for k in keys if isinstance(k, list) and len(k) == 4 and isinstance(k[2], dict)]
        keys = keys[:: max(1, len(keys) // per_dataset)][:per_dataset]
        tally = {}
        for key in keys:
            if ran >= total:
                break
            try:
                q = bi.Query(**key[2])
                if q.dataset != d["code"] or not bi._window_covers(d, q, st["window_from"]):
                    continue
                scope = Scope(all=True) if key[3] in ("ALL", "-") else Scope(all=False, sites=[str(s) for s in key[3]])
                ctx = SimpleNamespace(scope=scope, user_id=None)
                sql, binds, _ = bi.build_query(d, q, ctx)
                psql, pbinds, _ = bi.build_query(d, q, ctx, pg=target(st))
            except Exception:  # noqa: BLE001 - a logged query the current definition no longer accepts
                continue
            try:
                rows, _ = sfq.query(sf, sql, binds, max_rows=q.limit)
            except Exception:  # noqa: BLE001
                continue
            ran += 1
            cols = list(rows[0].keys()) if rows else []
            srows = [[_jsonable(r[c]) for c in cols] for r in rows]
            try:
                t0 = time.perf_counter()
                pcols, prows = pg_query(psql, pbinds)
                ms = int((time.perf_counter() - t0) * 1000)
                verdict, detail = compare(cols, srows, pcols, prows, truncated=len(srows) >= q.limit)
                if verdict == "mismatch" and _source_moved(d["source_object"], st["loaded_version"]):
                    verdict, detail = "inconclusive", "the source changed after the copy was loaded; " + (detail or "")
            except Exception as e:  # noqa: BLE001
                verdict, detail, ms = "error", str(e)[:400], None
            with db.tx() as cur:
                cur.execute("insert into mart.shadow_check (code, verdict, pg_ms, detail) values (%s,%s,%s,%s)",
                            (d["code"], verdict, ms, ("replay: " + detail) if detail else "replay"))
            tally[verdict] = tally.get(verdict, 0) + 1
            if verdict in ("mismatch", "error"):
                break                    # one is enough to hold the dataset back
        if tally:
            out[d["code"]] = tally
            _maybe_auto_serve(d["code"])
    return {"queries": ran, "datasets": out}


def _due(d: dict, st: dict, last_used, recent, boundary: bool = True) -> bool:
    dh = def_hash(d)
    if st["last_error"] and st["last_attempt_at"] and _age_min(st["last_attempt_at"]) < 60:
        return False                     # failed within the hour: wait
    if not boundary and not (st["mode"] == "mart" and not _quiet() and _morning_pending(st)):
        return False                     # between slot boundaries only the morning refresh may wake the warehouse
    if st["mode"] == "snowflake":        # too big: measured again when the definition changes, or daily
        return st["def_hash"] != dh or _age_min(st["last_attempt_at"]) > 24 * 60
    if st["mode"] in ("pending", "error") or not st["table_name"]:
        return True
    if st["def_hash"] != dh:
        return not _big(st) or _bulk_ok(st)   # a big rebuild waits for the quiet hours / morning refresh
    if _quiet():
        return False                     # schedulers are still writing: wait for the morning refresh
    if _morning_pending(st):
        # the morning refresh: every saved date of each dataset opened in the last morning_usage_days (20-Nov-2026:
        # was every dataset, used or not; with 428 it ran past 10:00 and held up the daytime refreshes)
        return last_used is not None and last_used > datetime.now(timezone.utc) - timedelta(days=_num("morning_usage_days"))
    if st["source_version"] is None:     # a source without change tokens: re-fingerprinted on a timer
        changed = True
    else:
        changed = st["source_version"] != st["loaded_version"]
    if not changed:
        return False
    if last_used is None or last_used < recent:
        return False                     # nobody is looking: the next morning refresh catches it up
    gap = _num("live_min_minutes")
    if st["source_version"] is None:
        gap = max(gap, 30)
    if _big(st):
        gap = max(gap, _num("day_big_minutes"))
    # Fixed slots (:00/:15/:30/:45 IST for 15 minutes): every changed dataset reloads in the first pass
    # of a slot, together, so the warehouse wakes once per slot instead of once per dataset.
    return _slot(datetime.now(timezone.utc), gap) > _slot(st["loaded_at"], gap)


def _slot(ts, gap: int) -> int:
    if ts is None:
        return -1
    return int(ts.timestamp() // (max(gap, 1) * 60))


def _age_min(ts) -> float:
    if ts is None:
        return 10 ** 7
    return (datetime.now(timezone.utc) - ts).total_seconds() / 60


def _connect(metadata_only: bool):
    from . import snowflake as sf
    if metadata_only:
        return sf.connect("pulse", {"job": "mart_watch"}, warehouse=NO_WAREHOUSE)
    return sf.connect("pulse", {"job": "mart_load"})


def check_versions(conn, bi_sources: set) -> dict:
    """Change tokens for the BI sources and every registered object; keeps mart.source_object current."""
    today = datetime.now(IST).date()
    with db.tx() as cur:
        cur.execute("delete from mart.source_object where last_used < now() - interval '7 days'")
        cur.execute("insert into mart.source_object (name) select unnest(%s::text[]) on conflict (name) do update"
                    " set last_used = now()", (sorted(bi_sources),))
        cur.execute("select name, volatile, ddl_checked, error, checked_at from mart.source_object")
        objs = cur.fetchall()
    # objects that failed last time are asked one by one, so they do not break a batch of 40, and only once an
    # hour: a view that does not exist yet, or one Snowflake keeps no table versions for, failed on every pass
    retry_at = datetime.now(timezone.utc) - timedelta(minutes=RETRY_FAILED_MIN)
    waiting = {o["name"] for o in objs if o["error"] and o["checked_at"] and o["checked_at"] > retry_at}
    raw = lcct_many(conn, [o["name"] for o in objs if not o["error"]])
    raw.update(lcct_many(conn, [o["name"] for o in objs if o["error"] and o["name"] not in waiting], batch=1))
    vol = volatility(conn, [o["name"] for o in objs if o["name"] not in waiting
                            and (o["ddl_checked"] is None or o["ddl_checked"] < today)])
    now_ist = datetime.now(IST)
    out = {}
    with db.tx() as cur:
        for o in objs:
            n = o["name"]
            if n in waiting:
                out[n] = None            # still failing: no token, as before; its row keeps the last check time
                continue
            v, err = raw.get(n, (None, "not checked"))
            kind = vol.get(n, o["volatile"])
            if v is not None and kind:
                v = "%s@%s" % (v, now_ist.strftime("%Y-%m-%dT%H" if kind == "hour" else "%Y-%m-%d"))
            out[n] = v
            cur.execute("update mart.source_object set changed_at = case when version is distinct from %s then now() else changed_at end,"
                        " version = %s, volatile = %s, checked_at = now(), error = %s,"
                        " ddl_checked = case when %s then %s else ddl_checked end where name = %s",
                        (v, v, kind, err, n in vol, today, n))
    return out


def lcct_many(conn, names: list[str], batch: int = 40) -> dict:
    """{name: (token, error)}: `batch` per statement, one by one when a batch fails (a missing object, or
    one Snowflake keeps no table versions for, is reported as untrackable)."""
    out = {}
    cur = conn.cursor()
    for i in range(0, len(names), batch):
        part = names[i:i + batch]
        try:
            cur.execute("select " + ", ".join("system$last_change_commit_time(%s)" for _ in part), part)
            for n, v in zip(part, cur.fetchone()):
                out[n] = (str(v), None)
        except Exception:  # noqa: BLE001
            for n in part:
                try:
                    cur.execute("select system$last_change_commit_time(%s)", (n,))
                    out[n] = (str(cur.fetchone()[0]), None)
                except Exception as e:  # noqa: BLE001
                    out[n] = (None, str(e)[:200])
    return out


def volatility(conn, names: list[str]) -> dict:
    """{name: '' | 'day' | 'hour'}: whether the view SQL, or a view it reads, uses the current date or time,
    in which case its result changes without any table changing. GET_DDL needs no warehouse."""
    out = {}
    cur = conn.cursor()
    ddl_cache: dict = {}
    for name in names:
        seen, todo, kind = set(), [name], ""
        while todo and len(seen) < 30 and kind != "hour":
            n = todo.pop()
            if n in seen:
                continue
            seen.add(n)
            if n not in ddl_cache:
                today = datetime.now(IST).date()
                ddl_cache[n] = None if _NO_DDL.get(n) == today else _ddl(cur, n)
                if ddl_cache[n] is None:
                    _NO_DDL[n] = today
            ddl = ddl_cache[n]
            if ddl is None:            # cannot see inside (no privilege, or missing): assume it may read the date
                kind = kind or "day"
                continue
            if not ddl:                # a table
                continue
            body = _strip_noise(ddl)
            if HOUR_RX.search(body):
                kind = "hour"
            elif DAY_RX.search(body):
                kind = "day"
            dbn, sch = n.split(".")[0], n.split(".")[1]
            ctes = {c.upper() for c in CTE_RX.findall(body)}
            for ref in REF_RX.findall(body):
                parts = [p.strip().strip('"').upper() for p in ref.split(".")]
                if len(parts) == 1 and (parts[0] in ctes or parts[0] in ("TABLE", "LATERAL", "VALUES")):
                    continue           # a CTE, table function or inline VALUES, not an object
                parts = ([dbn, sch] + parts) if len(parts) == 1 else ([dbn] + parts) if len(parts) == 2 else parts
                if parts[0] == "V2RETAIL":
                    todo.append(".".join(parts))
        out[name] = kind
    return out


def _ddl(cur, name: str) -> str | None:
    """A view's SQL; '' for a table; None when the role cannot see the object."""
    try:
        cur.execute("select get_ddl('view', %s)", (name,))
        return cur.fetchone()[0] or ""
    except Exception:  # noqa: BLE001
        pass
    try:
        cur.execute("select get_ddl('table', %s)", (name,))
        cur.fetchone()
        return ""
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------- loading
PG_TYPES = {1: "double precision", 2: 'text collate "C"', 3: "date", 4: "timestamp", 6: "timestamptz",
            7: "timestamptz", 8: "timestamp", 12: "time", 13: "boolean", 11: "bytea"}


def pg_type(desc) -> str:
    if desc.type_code == 0:
        if (desc.scale or 0) == 0 and (desc.precision or 38) <= 18:
            return "bigint"
        return "numeric"
    return PG_TYPES.get(desc.type_code, 'text collate "C"')


def _owner():
    conn = psycopg.connect(settings().database_owner_url)
    conn.execute("set timezone = 'GMT'")
    return conn


def load(d: dict, st: dict, sf) -> dict:
    """Bring one dataset's copy up to date; returns a short summary."""
    code, src = d["code"], d["source_object"].upper()
    cols = used_columns(d)
    with db.tx() as cur:
        cur.execute("update mart.dataset set last_attempt_at = now() where code = %s", (code,))
    cur = sf.cursor()
    cur.execute("select %s from %s limit 0" % (", ".join('"%s"' % c for c in cols), src))
    coldefs = [{"name": c.name.upper(), "pg_type": pg_type(c)} for c in cur.description]
    dcol = date_column(d)
    if dcol and {c["name"]: c["pg_type"] for c in coldefs}.get(dcol) not in ("date", "timestamp", "timestamptz"):
        dcol = None
    rid = _run_start(code)
    try:
        out = (_load_by_date if dcol else _load_whole)(d, st, sf, src, cols, coldefs, dcol)
        _run_end(rid, "skipped" if out.get("kind") == "skip" else "ok", out)
        return out
    except Exception as e:
        _run_end(rid, "failed", {"message": str(e)[:500]})
        raise


def _key_sf(dcol: str) -> str:
    return "coalesce(to_varchar(to_date(\"%s\")), '')" % dcol


def _key_pg(dcol: str) -> str:
    return "coalesce((\"%s\")::date::text, '')" % dcol


def _create_sql(table: str, coldefs) -> str:
    # 30-Nov-2026: UNLOGGED - a copy is rebuilt from Snowflake, so it needs no crash-recovery log. Logged copies wrote
    # every row twice (table + WAL): ~11 GB of WAL an hour since Oct, which starved sign-in and page queries of disk.
    # After a crash Postgres empties unlogged tables; reset_emptied_copies() then re-copies them (served from Snowflake
    # meanwhile).
    return 'create unlogged table mart."%s" (%s)' % (table, ", ".join('"%s" %s' % (c["name"], c["pg_type"]) for c in coldefs))


def _load_by_date(d, st, sf, src, cols, coldefs, dcol) -> dict:
    code, qcols = d["code"], ", ".join('"%s"' % c for c in cols)
    rebuild = not st["table_name"] or st["def_hash"] != def_hash(d) or (st["columns"] or []) != coldefs
    full = rebuild or _morning_pending(st)
    # Every saved date is re-checked whenever the source changes; only dates whose count or hash moved are
    # pulled again, so days already copied stay saved. Checking only recent dates was wrong: in-transit and
    # pending lists drop rows from old dates, and HR tables keyed by joining date change on old dates. A
    # window copy re-checks its window (it holds nothing older); its size is re-evaluated each morning.
    lo = None if full else st["window_from"]
    cur = sf.cursor()
    sql = "select %s k, count(*) n, to_varchar(hash_agg(%s)) h from %s" % (_key_sf(dcol), qcols, src)
    if lo:
        cur.execute(sql + " where to_date(\"%s\") >= %%s group by 1" % dcol, (lo,))
    else:
        cur.execute(sql + " group by 1")
    remote = {r[0]: (int(r[1]), r[2]) for r in cur.fetchall()}
    window = None if full else st["window_from"]
    if full:
        total = sum(n for n, _ in remote.values())
        if total > _num("max_rows"):
            if not d.get("snapshot_dim"):
                return _too_big(d, st, total, "no snapshot date to keep a window of")
            keep, acc = [], 0
            for k in sorted((k for k in remote if k), reverse=True):
                if acc + remote[k][0] > _num("window_max_rows"):
                    break
                keep.append(k)
                acc += remote[k][0]
            if not keep:
                return _too_big(d, st, total, "its newest date alone holds %d rows" % remote[max(k for k in remote if k)][0])
            window = min(keep)
            remote = {k: remote[k] for k in keep}
        if not st["table_name"] and not _bulk_ok(st) and sum(n for n, _ in remote.values()) > _num("first_load_daytime_max_rows"):
            with db.tx() as c:
                c.execute("update mart.dataset set rows = %s, mode = 'pending', def_hash = null where code = %s",
                          (sum(n for n, _ in remote.values()), code))
            return {"kind": "skip", "reason": "first copy of %d rows waits for the night" % sum(n for n, _ in remote.values())}
    with db.tx() as c:
        c.execute("select d, rows, hash from mart.dataset_date where code = %s", (code,))
        local = {} if rebuild else {r["d"]: (r["rows"], r["hash"]) for r in c.fetchall()}
        if full and local:
            # the nightly check also counts what the copy really holds, so damage done outside this module
            # (a restore, a manual delete) is repaired too
            c.execute('select %s k, count(*) n from mart."%s" group by 1' % (_key_pg(dcol), st["table_name"]))
            actual = {r["k"]: r["n"] for r in c.fetchall()}
            local = {k: v if actual.get(k, 0) == v[0] else (actual.get(k, 0), "") for k, v in local.items()}
            local.update({k: (n, "") for k, n in actual.items() if k not in local})
    # only dates inside the re-checked range can be judged changed or removed
    scope_local = local if not lo else {k: v for k, v in local.items() if k >= lo}
    changed = sorted(k for k, v in remote.items() if scope_local.get(k) != v)
    removed = sorted(k for k in scope_local if k not in remote)
    tail = changed and changed == sorted(k for k in remote if k >= changed[0])
    if len(changed) > 400:      # pull a contiguous range instead of a long IN list
        changed, tail = sorted(k for k in remote if k >= changed[0]), True
    if not changed and not removed and not rebuild:
        _mark_loaded(d, coldefs, dcol, None, window, full=full)
        return {"kind": "skip", "reason": "no date changed"}
    table = "ds_" + code
    with _owner() as pg:
        with pg.cursor() as pc:
            if rebuild:
                pc.execute('drop table if exists mart."%s__new"' % table)
                pc.execute(_create_sql(table + "__new", coldefs))
                tgt = '"%s__new"' % table
            else:
                tgt = '"%s"' % table
                pc.execute('delete from mart.%s where %s = any(%%s)' % (tgt, _key_pg(dcol)), (changed + removed,))
            n = 0
            if changed and tail:
                pull = "select %s from %s where %s >= %%s" % (qcols, src, _key_sf(dcol))
                n = _copy(sf, pc, pull, [changed[0]], tgt, cols)
            elif changed:
                pull = "select %s from %s where %s in (%s)" % (qcols, src, _key_sf(dcol), ", ".join(["%s"] * len(changed)))
                n = _copy(sf, pc, pull, changed, tgt, cols)
            pc.execute("select %s, count(*) from mart.%s where %s = any(%%s) group by 1" % (_key_pg(dcol), tgt, _key_pg(dcol)),
                       (changed,))
            got = dict(pc.fetchall())
            bad = [k for k in changed if got.get(k, 0) != remote[k][0]]
            if bad:
                raise MartError("rows for %d date(s) differ after the copy (%s: %s here, %s in Snowflake); the source"
                                " changed while it was read, so the copy is kept as it was and retried"
                                % (len(bad), bad[0] or "no date", got.get(bad[0], 0), remote[bad[0]][0]))
            if rebuild:
                _swap(pc, table, d, dcol)
                pc.execute("delete from mart.dataset_date where code = %s", (code,))
                keys = list(remote)
            else:
                pc.execute("delete from mart.dataset_date where code = %s and d = any(%s)", (code, changed + removed))
                keys = changed
            pc.executemany("insert into mart.dataset_date (code, d, rows, hash) values (%s,%s,%s,%s)",
                           [(code, k, remote[k][0], remote[k][1]) for k in keys])
            pc.execute("update mart.dataset set table_name = %s where code = %s", (table, code))
        pg.commit()
        pg.autocommit = True
        pg.execute('analyze mart."%s"' % table)
    _mark_loaded(d, coldefs, dcol, table, window, full=full)
    return {"kind": "rebuild" if rebuild else "dates", "dates": len(changed), "removed": len(removed), "rows": n,
            "window_from": window}


def _load_whole(d, st, sf, src, cols, coldefs, dcol=None) -> dict:
    code, qcols = d["code"], ", ".join('"%s"' % c for c in cols)
    cur = sf.cursor()
    cur.execute("select count(*), to_varchar(hash_agg(%s)) from %s" % (qcols, src))
    total, h = cur.fetchone()
    total = int(total)
    if total > _num("max_rows"):
        return _too_big(d, st, total, "no date column to load it day by day")
    if not st["table_name"] and not _bulk_ok(st) and total > _num("first_load_daytime_max_rows"):
        with db.tx() as c:
            c.execute("update mart.dataset set rows = %s, mode = 'pending', def_hash = null where code = %s", (total, code))
        return {"kind": "skip", "reason": "first copy of %d rows waits for the night" % total}
    fp = "%d:%s" % (total, h)
    if st["table_name"] and st["fingerprint"] == fp and st["def_hash"] == def_hash(d) and (st["columns"] or []) == coldefs:
        _mark_loaded(d, coldefs, None, None, None, full=True, fingerprint=fp, rows=total)
        return {"kind": "skip", "reason": "content unchanged"}
    table = "ds_" + code
    with _owner() as pg:
        with pg.cursor() as pc:
            pc.execute('drop table if exists mart."%s__new"' % table)
            pc.execute(_create_sql(table + "__new", coldefs))
            n = _copy(sf, pc, "select %s from %s" % (qcols, src), [], '"%s__new"' % table, cols)
            if n != total:
                raise MartError("copied %d rows but Snowflake counted %d; the source changed while it was read, so the"
                                " copy is kept as it was and retried" % (n, total))
            _swap(pc, table, d, None)
            pc.execute("update mart.dataset set table_name = %s where code = %s", (table, code))
        pg.commit()
        pg.autocommit = True
        pg.execute('analyze mart."%s"' % table)
    _mark_loaded(d, coldefs, None, table, None, full=True, fingerprint=fp, rows=n)
    return {"kind": "full", "rows": n}


def _copy(sf, pc, sql, params, tgt, cols) -> int:
    cur = sf.cursor()
    cur.execute(sql, params or None)
    n = 0
    with pc.copy("copy mart.%s (%s) from stdin" % (tgt, ", ".join('"%s"' % c for c in cols))) as cp:
        while True:
            batch = cur.fetchmany(20000)
            if not batch:
                break
            for r in batch:
                cp.write_row([v.replace("\x00", "") if isinstance(v, str) else v for v in r])
            n += len(batch)
    return n


def _swap(pc, table, d, dcol):
    """Index the new copy, then replace the old one; readers see the old copy until commit."""
    new = table + "__new"
    if dcol:
        pc.execute('create index on mart."%s" ("%s")' % (new, dcol))
    if d.get("scope_column"):
        pc.execute('create index on mart."%s" (upper(("%s")::text))' % (new, d["scope_column"]))
    pc.execute('drop table if exists mart."%s"' % table)
    pc.execute('alter table mart."%s" rename to "%s"' % (new, table))
    pc.execute("select indexname from pg_indexes where schemaname = 'mart' and tablename = %s", (table,))
    for i, (ix,) in enumerate(pc.fetchall()):
        pc.execute('alter index mart."%s" rename to "%s_ix%d_%s"' % (ix, table[:40], i, hashlib.md5(
            (ix + str(time.time())).encode(), usedforsecurity=False).hexdigest()[:6]))   # 08-Dec-2026 security: md5 only makes a unique index name


def _too_big(d, st, total, why) -> dict:
    with _owner() as pg:
        if st["table_name"]:
            pg.execute('drop table if exists mart."%s"' % st["table_name"])
        pg.execute("delete from mart.dataset_date where code = %s", (d["code"],))
        pg.execute("update mart.dataset set mode = 'snowflake', serve = false, table_name = null, def_hash = %s, rows = %s,"
                   " note = %s, last_error = null where code = %s",
                   (def_hash(d), total, "stays on Snowflake: %d rows, %s" % (total, why), d["code"]))
        pg.commit()
    return {"kind": "skip", "reason": "too big (%d rows)" % total}


def _mark_loaded(d, coldefs, dcol, table, window, full=False, fingerprint=None, rows=None):
    """Record a successful pass. A pass that found nothing to change still moves loaded_version on."""
    with db.tx() as cur:
        if dcol:
            cur.execute("select coalesce(sum(rows), 0) n from mart.dataset_date where code = %s", (d["code"],))
            rows = cur.fetchone()["n"]
        cur.execute("update mart.dataset set mode = 'mart', date_col = %s, columns = %s, def_hash = %s,"
                    " rows = coalesce(%s, rows), loaded_at = now(), loaded_version = source_version, last_error = null,"
                    " window_from = %s, fingerprint = coalesce(%s, fingerprint),"
                    " full_check_at = case when %s then now() else full_check_at end"
                    + (", table_name = %s" if table else "") + " where code = %s",
                    (dcol, json.dumps(coldefs), def_hash(d), rows, window, fingerprint, full)
                    + ((table,) if table else ()) + (d["code"],))
    _forget(d["code"])


def _run_start(code) -> int:
    with db.tx() as cur:
        cur.execute("insert into mart.load_run (code) values (%s) returning id", (code,))
        return cur.fetchone()["id"]


def _run_end(rid, status, out):
    with db.tx() as cur:
        cur.execute("update mart.load_run set finished_at = now(), status = %s, kind = %s, dates = %s, rows = %s, message = %s"
                    " where id = %s", (status, out.get("kind"), out.get("dates"), out.get("rows"),
                                       json.dumps(out, default=str)[:1000], rid))


def _cleanup(live: set):
    """Drop the copies of datasets that were deleted or are no longer live; trim old run records."""
    with db.tx() as cur:
        cur.execute("select code, table_name from mart.dataset")
        gone = [r for r in cur.fetchall() if r["code"] not in live]
        cur.execute("delete from mart.load_run where started_at < now() - interval '30 days'")
        cur.execute("delete from mart.shadow_check where ts < now() - interval '30 days'")
    if gone:
        with _owner() as pg:
            for r in gone:
                if r["table_name"]:
                    pg.execute('drop table if exists mart."%s"' % r["table_name"])
                pg.execute("delete from mart.dataset where code = %s", (r["code"],))
            pg.commit()


# ---------------------------------------------------------------- admin
def status() -> dict:
    with db.tx() as cur:
        cur.execute("select key, value from mart.setting order by key")
        sets = {r["key"]: r["value"] for r in cur.fetchall()}
        cur.execute("select m.code, m.mode, m.serve, m.rows, m.date_col, m.window_from, m.loaded_at, m.checked_at,"
                    " m.last_error, m.note, (m.loaded_version is not distinct from m.source_version) up_to_date,"
                    " count(s.*) filter (where s.verdict = 'ok') shadow_ok,"
                    " count(s.*) filter (where s.verdict in ('mismatch','error')) shadow_bad,"
                    " count(s.*) filter (where s.verdict = 'inconclusive') shadow_unsure"
                    " from mart.dataset m left join mart.shadow_check s on s.code = m.code and s.ts > now() - interval '7 days'"
                    " group by m.code order by m.code")
        rows = cur.fetchall()
        cur.execute("select code, verdict, ts, detail from mart.shadow_check where verdict in ('mismatch','error')"
                    " order by ts desc limit 50")
        bad = cur.fetchall()
        cut = _morning_cut()
        cur.execute("select count(*) filter (where full_check_at >= %s) done, count(*) filter (where mode = 'mart') copies,"
                    " max(full_check_at) filter (where full_check_at >= %s) last from mart.dataset", (cut, cut))
        m = cur.fetchone()
    return {"morning_refresh": {"since": _iso(cut), "datasets_done": m["done"], "copies": m["copies"],
                                "finished_last_at": _iso(m["last"])},
            "settings": sets, "datasets": [{k: _iso(v) for k, v in r.items()} for r in rows],
            "recent_mismatches": [{k: _iso(v) for k, v in r.items()} for r in bad]}
