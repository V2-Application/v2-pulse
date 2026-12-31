"""What Snowflake says about the added tables (last change, column list), read once for ALL server processes (31-Dec-2026).

Every web process used to ask INFORMATION_SCHEMA for every table on its own, every 5 minutes and again after each restart, and
the worker asked table by table: 40,000 queries a day, about 165 different ones. Now the answers are in Postgres (migration 0084):
  changed()  when an answer is too old, ONE process (the lease) asks for all tables in use with one query; the others use it
  columns()  a table's columns cannot change without its last change moving, so they are read again only then - one table at a
             time (the columns of all 65 tables in one query took over 50 s, those of one table take about 1 s)

The caller says how old an answer may be, and gets its real age. Without Postgres or the migration both raise Unshared, and the
caller asks Snowflake itself as before.
"""
import json
import logging
import time

from .. import db

log = logging.getLogger("pulse.sfmeta")
DB = "V2RETAIL"
LEASE_S = 60        # a process stopped in the middle of its query holds the others up no longer than this
WAIT_S = 20         # the longest wait for another process's answer, then the caller asks itself
MISSING_S = 30      # "Snowflake does not have it" is asked again soon: the table may just be being replaced


class Unshared(Exception):
    """No shared answer: ask Snowflake directly."""


def read_changed(read, names) -> dict:
    """{'SCHEMA.NAME': [last change, type, minutes since]} of the tables Snowflake has."""
    where = " OR ".join(["(TABLE_SCHEMA = %s AND TABLE_NAME = %s)"] * len(names))
    _n, rows = read("SELECT TABLE_SCHEMA || '.' || TABLE_NAME, TO_VARCHAR(LAST_ALTERED), DATEDIFF(MINUTE, LAST_ALTERED, CURRENT_TIMESTAMP()), TABLE_TYPE"
                    f" FROM {DB}.INFORMATION_SCHEMA.TABLES WHERE {where}", [p for n in names for p in n.split(".")])
    return {r[0]: [str(r[1]), str(r[3]).upper(), int(r[2])] for r in rows}


def read_columns(read, name) -> list:
    """[[column, type, scale], ...] in Snowflake's order."""
    _n, rows = read(f"SELECT COLUMN_NAME, DATA_TYPE, NUMERIC_SCALE FROM {DB}.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = %s"
                    " AND TABLE_NAME = %s ORDER BY ORDINAL_POSITION", name.split("."))
    return [[str(c or ""), str(t or "").upper(), None if s is None else int(s)] for c, t, s in rows]


def _pg(sql, params=()):
    try:
        with db.tx() as cur:
            cur.execute(sql, params)
            return cur.fetchall() if cur.description else []
    except Exception as e:   # noqa: BLE001 - Postgres away, or started before migration 0084
        raise Unshared(str(e)[:200]) from e


def now():
    """Postgres' time, for put(). None without Postgres."""
    try:
        return _pg("select now() t")[0]["t"]
    except Unshared:
        return None


def put(values: dict, at):
    """Keep last changes read by a query begun at `at`. A newer answer stays. Never an error."""
    if at is None or not values:
        return
    try:
        _pg("insert into ops.sf_meta (name, changed, read_at) select k, nullif(v, 'null'::jsonb), %s from jsonb_each(%s::jsonb) x(k, v)"
            " on conflict (name) do update set changed = excluded.changed, read_at = excluded.read_at where ops.sf_meta.read_at < excluded.read_at",
            (at, json.dumps(values)))
    except Unshared as e:
        log.warning("Snowflake answer not shared: %s", e)


def _claim(what):
    """Postgres' time when this process may ask Snowflake now, None while another one does."""
    got = _pg("insert into ops.sf_meta_lease (what, until) values (%s, now() + %s * interval '1 second') on conflict (what) do update"
              " set until = excluded.until where ops.sf_meta_lease.until < now() returning now() t", (what, LEASE_S))
    return got[0]["t"] if got else None


def _once(what, have, ask, older=lambda: None):
    """have() when it is there; or else one process does ask(), and the others take older() or wait for have()."""
    end = time.time() + WAIT_S
    while True:
        if (got := have()) is not None:
            return got
        if at := _claim(what):
            try:
                got = have()   # the process before this one may just have finished
                return got if got is not None else ask(at)
            finally:
                try:
                    _pg("delete from ops.sf_meta_lease where what = %s and until = %s + %s * interval '1 second'",
                        (what, at, LEASE_S))   # only its own: a slow query may have lost the lease to another process
                except Unshared:   # it ends by itself
                    pass
        if (got := older()) is not None:
            return got
        if time.time() > end:
            raise Unshared("another process has been asking Snowflake for too long")
        time.sleep(.25)


def changed(names, max_age, read, stale=None):
    """({'SCHEMA.NAME': [last change, type, minutes since], or None when Snowflake does not have it}, age in seconds), at most
    `max_age` old. While another process is asking, an answer up to `stale` seconds old is given at once."""
    names = sorted(set(names))
    if not names:
        return {}, 0.0

    def kept(limit):
        rows = _pg("select name, changed, extract(epoch from clock_timestamp() - read_at)::float8 age from ops.sf_meta where name = any(%s)", (names,))
        if len(rows) < len(names) or any(r["age"] > (limit if r["changed"] is not None else min(limit, MISSING_S)) for r in rows):
            return None
        return {r["name"]: r["changed"] for r in rows}, max(0.0, *(r["age"] for r in rows))

    def ask(at):
        """One query for the tables asked now and those in use."""
        t0 = time.time()
        used = _pg("select name from ops.sf_meta where changed is not null and asked_at > now() - interval '1 day'")
        every = sorted({*names, *(r["name"] for r in used)})
        got = read_changed(read, every)
        put({n: got.get(n) for n in every}, at)
        try:
            _pg("update ops.sf_meta set asked_at = now() where name = any(%s)", (names,))
        except Unshared:
            pass
        return {n: got.get(n) for n in names}, time.time() - t0
    return _once("changed", lambda: kept(max_age), ask, lambda: kept(stale) if stale else None)


def columns(name, max_age, read, stale=None):
    """([[column, type, scale], ...], age in seconds of what is known about the table); [] when Snowflake does not have it."""
    got, age = changed([name], max_age, read, stale)
    if got[name] is None:
        return [], age
    of = got[name][0]

    def kept():
        rows = _pg("select columns from ops.sf_meta where name = %s and columns_of = %s", (name, of))
        return rows[0]["columns"] if rows else None

    def ask(_at):   # read after `of`: columns newer than it are read once more, older ones cannot be kept under it
        cols = read_columns(read, name)
        if cols:
            try:
                _pg("update ops.sf_meta set columns = %s::jsonb, columns_of = %s where name = %s", (json.dumps(cols), of, name))
            except Unshared as e:
                log.warning("columns of %s not shared: %s", name, e)
        return cols
    return _once("columns " + name, kept, ask), age
