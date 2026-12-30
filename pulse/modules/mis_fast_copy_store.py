"""FAST COPY SETTINGS (26-Dec-2026, Nikhil: "control it from the MIS workspace, not from .env"): which tables have a DuckDB
copy, its limits, and how each copy is doing - in Postgres (migration 0058), changed on /mis/fast-copy.

config() is asked on every read of an added table: kept 5 seconds, and the last known settings stay in use while Postgres does
not answer. Never read = nothing is switched on = Snowflake answers.
"""
import dataclasses
import json
import logging
import threading
import time

from .. import db
from ..config import settings

log = logging.getLogger("pulse.fastcopy")
JOB = "mis_fast_copy"
KEEP_S = 5


@dataclasses.dataclass(frozen=True)
class Config:
    on: bool = False
    tables: frozenset = frozenset()     # 'SCHEMA.NAME'
    memory_gb: int = 3
    threads: int = 4
    plan_min: int | None = None         # how old the PR/PO and plan columns may be; None = Snowflake answers


_C = {"at": 0.0, "val": Config()}
_L = threading.Lock()


def short(name: str) -> str:
    """'V2RETAIL.REPORTING.T_X' / 'reporting.t_x' -> 'REPORTING.T_X'."""
    return ".".join(name.strip().upper().split(".")[-2:])


def _load() -> Config:
    with db.tx() as cur:
        cur.execute("select * from ops.fast_copy_setting where id = 1")
        s = cur.fetchone()
        cur.execute("select name from ops.fast_copy_table where enabled")
        return Config(s["enabled"], frozenset(r["name"] for r in cur.fetchall()), s["memory_gb"], s["threads"],
                      s.get("plan_age_min"))   # .get: this server may start before migration 0062


def config() -> Config:
    if time.time() - _C["at"] < KEEP_S or not _L.acquire(blocking=False):   # one thread reads, the others use what is known
        return _C["val"]
    try:
        _C["val"] = _load()
    except Exception as e:   # noqa: BLE001 - the last known settings stay
        log.warning("fast copy settings not read: %s", str(e)[:200])
    finally:
        _C["at"] = time.time()
        _L.release()
    return _C["val"]


def forget():
    """The next config() reads again (after a change in this process)."""
    _C["at"] = 0.0


# ── written by the worker ──
_COLS = {"state", "note", "pct", "error", "info"}


def mark(name: str, **f):
    """How a copy is doing, for the page. Never an error: the copy matters more than its status."""
    assert set(f) <= _COLS
    sets, vals = ["state_at = now()"], []
    for k, v in f.items():
        sets.append(k + " = %s")
        vals.append(json.dumps(v) if k == "info" and v is not None else v)
        if k == "error":
            sets.append("error_at = " + ("now()" if v else "null"))
    try:
        with db.tx() as cur:
            cur.execute(f"update ops.fast_copy_table set {', '.join(sets)} where name = %s", [*vals, short(name)])   # nosec B608 - fixed column names
    except Exception as e:   # noqa: BLE001
        log.warning("fast copy status of %s not saved: %s", name, str(e)[:200])


def heartbeat(folder: str, free_gb: int | None):
    try:
        with db.tx() as cur:
            cur.execute("update ops.fast_copy_setting set worker_at = now(), folder = %s, free_gb = %s where id = 1", (folder, free_gb))
    except Exception as e:   # noqa: BLE001
        log.warning("fast copy heartbeat not saved: %s", str(e)[:200])


def _names(where: str) -> set:
    try:
        with db.tx() as cur:
            cur.execute("select name from ops.fast_copy_table where " + where)   # nosec B608 - fixed text
            return {r["name"] for r in cur.fetchall()}
    except Exception as e:   # noqa: BLE001
        log.warning("fast copy requests not read: %s", str(e)[:200])
        return set()


def requests() -> set:
    return _names("enabled and refresh_requested_at is not null")


def deletes() -> set:
    return _names("not enabled and delete_requested_at is not null")


def requested(name: str):
    """When "Refresh now" was clicked, or None. It stays until request_done(): a restart of the server in the middle of a copy
    lost it (28-Dec-2026, two deployments within a minute of the click)."""
    try:
        with db.tx() as cur:
            cur.execute("select refresh_requested_at from ops.fast_copy_table where name = %s", (short(name),))
            r = cur.fetchone()
            return r["refresh_requested_at"] if r else None
    except Exception as e:   # noqa: BLE001
        log.warning("fast copy request of %s not read: %s", name, str(e)[:200])
        return None


def request_done(name: str, at):
    """The request of that time was served (or failed). A newer click stays."""
    try:
        with db.tx() as cur:
            cur.execute("update ops.fast_copy_table set refresh_requested_at = null where name = %s and refresh_requested_at <= %s", (short(name), at))
    except Exception as e:   # noqa: BLE001
        log.warning("fast copy request of %s not cleared: %s", name, str(e)[:200])


def unstick():
    """At the start of a run nothing is being copied yet: a "copying" left by a restart is over."""
    try:
        with db.tx() as cur:
            cur.execute("update ops.fast_copy_table set state = case when info is null then 'new' else 'ready' end, note = null, pct = null"
                        " where state = 'copying'")
    except Exception as e:   # noqa: BLE001
        log.warning("fast copy states not tidied: %s", str(e)[:200])


def deleted(name: str):
    try:
        with db.tx() as cur:
            cur.execute("update ops.fast_copy_table set delete_requested_at = null, info = null, state = 'new', note = null, pct = null,"
                        " error = null, error_at = null, state_at = now() where name = %s and not enabled", (short(name),))
    except Exception as e:   # noqa: BLE001 - asked again at the next check
        log.warning("fast copy delete of %s not saved: %s", name, str(e)[:200])


# ── start-up ──
def import_env(cur):
    """Once: the tables of PULSE_FAST_COPY. A server without that setting (dev, on the same database) leaves the import to the
    one that has it."""
    names = {short(x) for x in str(settings().fast_copy or "").split(",") if "." in x}
    if not names:
        return
    cur.execute("update ops.fast_copy_setting set env_imported = true where id = 1 and not env_imported returning id")
    if cur.fetchone():
        for n in sorted(names):
            cur.execute("insert into ops.fast_copy_table (name, enabled, updated_by) values (%s, true, 'env.bat') on conflict (name) do nothing", (n,))
