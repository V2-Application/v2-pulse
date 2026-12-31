"""FAST COPY (24-Dec-2026, Nikhil: "how will we get the data instantly on page load or column filter"): a copy of an added
Snowflake table (mis_sf_table) in a DuckDB file on the server, so a page or filter need not go to Snowflake. Trial on
T_ST_MJ_GEN_CLR (1.83 crore rows): a store filter 0.03 - 0.05 s, was 1.2 - 2.8 s, with the same figures.

Which tables, and the most one server process may use: the page /mis/fast-copy (26-Dec-2026; mis_fast_copy_store, _admin).
PULSE_FAST_COPY_DIR = where the files are.

  refresh()  worker job mis_fast_copy (or by hand: python -m pulse.modules.mis_fast_copy): table changed -> download, build a
             new file, swap the pointer <table>.json. The file in use is never written to.
  reader()   wraps the explorer's read(). The copy answers only when it is certain to give Snowflake's answer: it was made
             from the table as it is now (and the area table of the PSF totals), the query reads nothing else, and every function in
             it is in _FUNCS. Anything else, and any error, goes to Snowflake as before.

LAYOUT COLUMNS (28-Dec-2026, Nikhil: "storing data in duckdb still showing loading, why?" - 13.6 s): the MR-ST and MR-DC-MJ layouts join
and split figures over the whole table for each page. Now Snowflake works these helper columns out once, for the download
(ex.copy_wide), and the copy holds the results: `noted` remembers which text of the FROM stands for them, `_plain` puts the table back.
The PR/PO and purchase plan helpers change through the day: they are used while younger than the limit set on the page.

ST-GRID-REPORT (28-Dec-2026, Nikhil: 57 s a page): a report of eleven tables, no table of its own (spec "virtual"). Its copy is the finished
UNION ALL, and `_page` finds a page's rows before it works out their 130 columns.

PLANNING REPORTS (29-Dec-2026, Nikhil: PLANNING ROLLING GAP ST-MJ "in duckdb as well"): a report on a view that is a plain SELECT of ONE stored table
(attach). The copy is made from the view, its version is that of the table. Not for a view that works its figures out itself or by date.
"""
import collections
import datetime
import hashlib
import json
import logging
import os
import pathlib
import re
import shutil
import threading
import time

from ..config import settings
from . import mis_fast_copy_store as store

log = logging.getLogger("pulse.fastcopy")
CHECK_S, STALE_S = 300, 900     # the versions in Snowflake are read again after 5 min; older than 15 min = not trusted
SETTLE_MIN = 5                  # a table changed in the last minutes may still be loading
MIN_FREE_GB = 20
FORMAT = 2                      # of a copy with the layout columns worked out; an older one is made again
T = "fast_t"
_MACROS = ("iff(a, b, d) AS CASE WHEN a THEN b ELSE d END", "nvl(a, b) AS COALESCE(a, b)", "to_varchar(a) AS CAST(a AS VARCHAR)",
           "greatest_ignore_nulls(a, b) AS GREATEST(a, b)", "least_ignore_nulls(a, b) AS LEAST(a, b)",
           # with an empty value: empty in Snowflake, the other value in DuckDB (three values: no such macro, Snowflake answers)
           "sf_greatest(a, b) AS CASE WHEN a IS NULL OR b IS NULL THEN NULL ELSE GREATEST(a, b) END")
# functions (and words that may stand before a bracket) with the same meaning in both; CEIL / FLOOR(x, n), GREATEST, LISTAGG,
# DATE functions ... are not: such a query goes to Snowflake
_FUNCS = {"IFF", "CHR", "NVL", "COALESCE", "NULLIF", "TO_VARCHAR", "TRIM", "UPPER", "COUNT", "SUM", "MIN", "MAX", "AVG", "ANY_VALUE", "ABS", "ROUND",
          "POWER", "SQRT", "MOD", "CAST", "DAY", "DATEADD", "GROUPING", "GREATEST_IGNORE_NULLS", "SF_GREATEST", "LEAST_IGNORE_NULLS",
          "SELECT", "FROM", "WHERE", "IN", "AND", "OR", "NOT", "AS", "BY", "SETS", "OVER", "ON", "ALL", "THEN", "ELSE", "WHEN", "DISTINCT", "BETWEEN", "JOIN", "TRY_STRPTIME"}
_LOCK = threading.Lock()
_OPEN: dict = {}                # slug -> {"mtime", "seen", "info", "conn"}
_SIG: dict = {}                 # slug -> {"at", "sig", "busy"}


def names() -> set:
    """The tables switched on, as 'SCHEMA.NAME'."""
    c = store.config()
    return set(c.tables) if c.on else set()


def enabled(name: str) -> bool:
    return store.short(name) in names()


def _dir() -> pathlib.Path:
    return pathlib.Path(settings().fast_copy_dir)


def _slug(name):
    return ".".join(name.split(".")[-2:]).lower()


# ── the layouts' worked-out columns ──
def noted(ex, source, inner, need):
    """`source`, noting each FROM it makes with helper columns: {its text: (the FROM without them, the helpers)}."""
    texts = ex.copy_texts = collections.OrderedDict()

    def src(ready, keys=None):
        text = source(ready, keys)
        hs = set().union(*(need[k] for k in keys or [] if k in need))
        if text not in texts and text != (base := inner(ready, keys)):
            texts[text] = (base, frozenset(hs))
            while len(texts) > 200:
                try:
                    texts.popitem(last=False)
                except KeyError:   # another thread was first
                    break
        return text
    return src


def _plain(ex, sql):
    """(the query on the table itself, the helper columns it needs)."""
    hs = set()
    for text, (base, need) in list((getattr(ex, "copy_texts", None) or {}).items()):
        if text in sql:
            sql, hs = sql.replace(text, base), hs | need
    return sql, hs


# ── the SQL ──
def _duck(sql):
    """Snowflake's spelling -> DuckDB's, for the few things the explorers write differently."""
    q = re.sub(r"::FLOAT\b", "::DOUBLE", sql)
    return re.sub(r"DATEADD\(DAY, (-?\d+), (\w+)\)", r"(\2 + INTERVAL (\1) DAY)", q)


def translate(sql, params, spec, info):
    """The query on the copy, or None when it has to go to Snowflake."""
    if spec["src"] not in sql:
        return None
    q = sql.replace(spec["full"], T).replace(spec["src"], T)
    for table, mine in (info.get("sides") or {}).items():   # the small tables the layouts join, kept in the copy
        q = re.sub(re.escape(table) + r'(?![\w$."])', mine, q)
    if "sides" in info:   # a copy made before 26-Dec-2026 has no SF_GREATEST
        q = re.sub(r"\bGREATEST\(", "SF_GREATEST(", q)
    q = re.sub(r"TRY_TO_DATE\((\"?\w+\"?), 'MON-YY'\)", r"CAST(TRY_STRPTIME(\1, '%b-%y') AS DATE)", q)   # 'JUN-27': the month headings' sort
    bare = re.sub(r"'(?:[^']|'')*'", "''", q)
    if "V2RETAIL" in bare.upper() or "%" in bare.replace("%s", ""):
        return None
    fns = {f.upper() for f in re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(", re.sub(r'"[^"]*"', '""', bare))}
    if fns - _FUNCS:
        return None
    if re.search(r"TO_VARCHAR\([^()]*,", bare) or any(re.search(r'TO_VARCHAR\("?%s"?\)' % re.escape(c), bare) for c in info["stamps"]):
        return None             # a date format / a time as text is written differently
    if len(re.findall("%s", q)) != len(params or []) or (re.search(r"LIKE\b", bare.upper()) and any("\\" in str(p) for p in params or [])):
        return None
    if spec["full"] != spec["src"] and spec["full"] in sql and not info.get("area"):
        return None
    # TRIM on a column without outer spaces only keeps DuckDB from skipping the other stores' blocks
    trimmed = set(info["trimmed"])
    q = re.sub(r'TRIM\(TO_VARCHAR\("(\w+)"\)\) IN \(', lambda m: f'"{m.group(1)}" IN (' if m.group(1) in trimmed else m.group(0), q)
    return _duck(q).replace("%s", "?")


# ── reading ──
def _limit(c, limits):
    c.execute(f"SET memory_limit='{int(limits[0])}GB'")
    c.execute(f"SET threads={int(limits[1])}")


def _limits():
    s = store.config()
    return s.memory_gb, s.threads


def _connect(path, read_only):
    import duckdb
    c = duckdb.connect(str(path), read_only=read_only)
    _limit(c, _limits())
    return c


def tidy():
    """Close the copies switched off (Windows cannot delete an open file) and give the open ones the limits as they are now."""
    on, limits = {_slug(n) for n in names()}, _limits()
    with _LOCK:
        off = [_OPEN.pop(k) for k in list(_OPEN) if k not in on]
        kept = [x for x in _OPEN.values() if x["conn"] and x.get("limits") != limits]
    for x in off:
        if x["conn"]:
            x["conn"].close()   # a query still running has its own cursor and finishes
    for x in kept:
        try:
            _limit(x["conn"], limits)
            x["limits"] = limits
        except Exception as e:   # noqa: BLE001 - tried again at the next round
            log.warning("fast copy limits not changed: %s", str(e)[:200])


def watch():
    """Web processes: tidy() every 30 seconds (called once from mis_sf_table.mount)."""
    def loop():
        while True:
            time.sleep(30)
            try:
                tidy()
            except Exception:   # noqa: BLE001
                log.exception("fast copy tidy failed")
    threading.Thread(target=loop, name="fast-copy-tidy", daemon=True).start()


def _current(name):
    """{"info", "conn"} of the newest finished copy, or None. The pointer is looked at every 5 seconds."""
    k, p = _slug(name), _dir() / f"{_slug(name)}.json"
    with _LOCK:
        cur = _OPEN.get(k)
        if cur and time.time() - cur["seen"] < 5:
            return cur if cur["conn"] else None
        try:
            mt = p.stat().st_mtime_ns
        except OSError:
            _OPEN[k] = {"mtime": 0, "seen": time.time(), "info": None, "conn": None}
            return None
        if cur and cur["mtime"] == mt:
            cur["seen"] = time.time()
            return cur if cur["conn"] else None
        info, conn = None, None
        try:
            info = json.loads(p.read_text(encoding="utf-8"))
            if cur and cur["conn"] and cur["info"]["file"] == info["file"]:   # only its times were written again
                cur.update(mtime=mt, seen=time.time(), info=info)
                return cur
            conn = _connect(_dir() / info["file"], True)
            conn.execute("SET enable_external_access=false")
        except Exception as e:   # noqa: BLE001 - Snowflake answers instead
            log.warning("fast copy of %s cannot be opened: %s", name, str(e)[:300])
            conn = None
        _OPEN[k] = {"mtime": mt, "seen": time.time(), "info": info, "conn": conn}   # queries still running keep the old one
        return _OPEN[k] if conn else None


VIRTUAL = {"V2RETAIL.REPORTING.ST_GRID_REPORT", "V2RETAIL.REPORTING.ST_MJ_GRID_REPORT", "V2RETAIL.REPORTING.DC_GRID_REPORT",
           "V2RETAIL.PULSE.ALC_CO_ART_REPORT", "V2RETAIL.PULSE.ALC_CO_VAR_ART_REPORT",
           "V2RETAIL.PULSE.ALC_CO_MJ_REPORT", "V2RETAIL.PULSE.ALC_ST_ONE_REPORT",
           "V2RETAIL.PULSE.ALC_ST_GEN_CLR_REPORT", "V2RETAIL.PULSE.ALC_ST_VAR_ART_REPORT"}   # reports without a table of their own: their versions are those of the tables they read


REPORTS: dict = {}              # stored table -> [the explorers of the reports on it], see attach()


def attach(ex, table, view):
    """`ex` reads `view`, a plain SELECT of the stored `table`: the table's copy answers it when switched on in /mis/fast-copy."""
    ex.fast_spec = {"src": view, "full": view, "base": view, "cols": set(), "area": None, "order": ["ST_CD", "MAJ_CAT"],
                    "own_build": True}   # its page's build_id is not the table's version: the version read from Snowflake decides alone
    ex.read, ex.data_from = reader(ex, table, ex.read), answered_by
    REPORTS.setdefault(table, []).append(ex)


def reports() -> dict:
    """REPORTS, also in a process that has not loaded the reports yet (the worker)."""
    from . import mis_pln_explorers   # noqa: F401 - its import fills REPORTS
    return REPORTS


def explorer(name):
    """The explorer whose table `name` is: a report's, else that of the added table."""
    from . import mis_sf_table as sft
    return reports()[name][0] if name in reports() else sft.explorer(name)


def _others(spec):
    """The other tables a copy is made from: the area table, the snapshots of a joined column (spec "more")."""
    return [x for x in [spec["area"], *(spec.get("more") or [])] if x]


def signature(read, name, others=()):
    """{table: its last change} in Snowflake + "_age" (minutes since the newest change)."""
    tabs = [t for t in [name, *others] if t not in VIRTUAL]
    ors = " OR ".join(["(TABLE_SCHEMA = %s AND TABLE_NAME = %s)"] * len(tabs))
    _n, rows = read("SELECT TABLE_SCHEMA || '.' || TABLE_NAME, TO_VARCHAR(LAST_ALTERED), DATEDIFF(MINUTE, LAST_ALTERED, CURRENT_TIMESTAMP()), TABLE_TYPE"
                    f" FROM V2RETAIL.INFORMATION_SCHEMA.TABLES WHERE {ors}", [p for t in tabs for p in t.split(".")[-2:]])
    if len(rows) != len(tabs):
        raise RuntimeError("table not found: " + ", ".join(tabs))
    odd = [r[0] for r in rows if str(r[3]).upper() != "BASE TABLE"]
    if odd:   # LAST_ALTERED of a view does not move with its data: old figures would pass as new
        raise RuntimeError("not a table, so a copy cannot be trusted: " + ", ".join(odd))
    return {r[0]: str(r[1]) for r in rows}, min(int(r[2]) for r in rows)


def _live_sig(read, name, others, wait=0):
    """The versions in Snowflake as last read; read again in a thread. None until known - with `wait`, up to that many seconds
    (~0.5 s; 28-Dec-2026: after 15 quiet minutes the first visitor went to Snowflake for the whole report)."""
    k = _slug(name)
    with _LOCK:
        s = _SIG.setdefault(k, {"at": 0.0, "sig": None, "busy": False, "done": threading.Event()})
        age = time.time() - s["at"]
        go = age > CHECK_S and not s["busy"]
        if go:
            s["busy"] = True
            s["done"].clear()

    def look():
        try:
            s["sig"], _age = signature(read, name, others)
            s["at"] = time.time()
        except Exception as e:   # noqa: BLE001 - not known = not trusted
            log.warning("fast copy: version of %s not read: %s", name, str(e)[:200])
        finally:
            s["busy"] = False
            s["done"].set()
    if go:
        threading.Thread(target=look, name="fast-copy-sig", daemon=True).start()
    if age > STALE_S and wait:
        s["done"].wait(wait)
        age = time.time() - s["at"]
    return s["sig"] if age <= STALE_S else None


def prime(ex, name, read):
    """At start-up: open the copy and read the versions, so the first visitor already gets it."""
    if enabled(name) and _current(name):
        _live_sig(read, name, _others(ex.fast_spec))


_TL = threading.local()
_IST = datetime.timezone(datetime.timedelta(minutes=330))


def answered_by():
    """Where this thread's last read came from, for the page's footer: {"name", "at" (the copy's data time, IST)}."""
    return getattr(_TL, "by", None)


def _ist(stamp):
    """'2026-12-23 16:50:04.408 -0800' -> '24-Dec 06:20 IST'."""
    try:
        t = datetime.datetime.strptime(re.sub(r"\.\d+|\|.*", "", str(stamp)), "%Y-%m-%d %H:%M:%S %z")
        return t.astimezone(_IST).strftime("%d-%b %H:%M IST")
    except ValueError:
        return None


def reader(ex, name, read):
    """The explorer's read(sql, params): from the copy when it can answer, else from Snowflake."""
    def fast(sql, params=None):
        _TL.by = {"name": "Snowflake", "at": None}
        if enabled(name):
            try:
                got = _answer(ex, name, read, sql, params)
            except Exception as e:   # noqa: BLE001 - never a broken page because of the copy
                log.warning("fast copy of %s: Snowflake answers instead (%s)", name, str(e)[:300])
                got = None
            if got is not None:
                _TL.by = {"name": "DuckDB", "at": _TL.at}
                return got
        return read(sql, params)
    return fast


def attach_view(ex, table, view, text):
    """`ex` reads `view`, whose rows are `text`, a SELECT of the added `table` (written {table}) alone (30-Dec-2026, Nikhil: the allocation gap report "in fast copy as
    well"): the table's own copy answers it, no second copy is made. Anything else goes to Snowflake, to the view itself."""
    read = ex.read

    def fast(sql, params=None):
        _TL.by = {"name": "Snowflake", "at": None}
        if view in sql and enabled(table):
            try:
                from . import mis_sf_table as sft
                own = sft.explorer(table)
                got = _answer(own, table, sft._read, sql.replace(view, text.replace("{table}", own.fast_spec["src"])), params)
            except Exception as e:   # noqa: BLE001 - never a broken page because of the copy
                log.warning("fast copy of %s: Snowflake answers %s instead (%s)", table, view, str(e)[:300])
                got = None
            if got is not None:
                _TL.by = {"name": "DuckDB", "at": _TL.at}
                return got
        return read(sql, params)
    ex.read, ex.data_from = fast, answered_by


WHY = {"off": "fast copy is off for this table", "none": "no copy has been made yet", "old": "the table has changed since the copy was made",
       "layout": "the copy does not hold this layout's columns yet", "plan_off": "PR/PO and plan columns are set to read from Snowflake",
       "plan_old": "the PR/PO and plan columns in the copy are too old", "query": "the query uses something the copy cannot answer", "session": "the copy holds the newest ARS session only"}


class Miss(Exception):
    """Snowflake has to answer; str() = the reason, a key of WHY."""


def check(ex, name, read, sql, params, wait=0):
    """(the open copy, the query on it, whether it uses plan columns), or Miss with the reason."""
    if not enabled(name):
        raise Miss("off")
    sql, helpers = _plain(ex, sql)
    if ex.fast_spec.get("joined"):   # the copy has the joined column itself
        sql = sql.replace(ex.fast_spec["joined"], ex.fast_spec["src"])
    if ex.fast_spec["src"] not in sql:
        raise Miss("query")
    cur = _current(name)
    if not cur:
        raise Miss("none")
    info = cur["info"]
    asked = ex.fast_spec["picked"](sql, params) if ex.fast_spec.get("picked") else None   # a copy of the newest session (mis_alc_st_art)
    if asked and not set(asked) <= _kept((info.get("file"), "sessions"), lambda: {r[0] for r in cur["conn"].cursor().execute(f"SELECT DISTINCT ARS_SESSION FROM {T}").fetchall()}):
        raise Miss("session")
    if not helpers <= set(info.get("wide") or ()):
        raise Miss("layout")
    plan = bool(helpers & set(info.get("plan") or ()))
    if plan:
        limit = store.config().plan_min
        if not limit:
            raise Miss("plan_off")
        if time.time() - info.get("plan_at", 0) > limit * 60:
            raise Miss("plan_old")
    live = _live_sig(read, name, _others(ex.fast_spec), wait)
    if live != info["sig"] or not ex.fast_spec.get("own_build") and str(ex.meta_fn(False)["ready"]["build_id"]) != info["build_id"]:
        raise Miss("old")
    q = translate(sql, params, ex.fast_spec, info)
    if q is None:
        raise Miss("query")
    return cur, q, plan


def _kept(key, work):
    """work(), kept for the copy key[0] (None = not kept)."""
    n = _COUNTS.get(key) if key[0] else None
    if n is None:
        n = work()
        with _LOCK:
            _COUNTS[key] = n
            while len(_COUNTS) > 500:
                _COUNTS.popitem(last=False)
    return n


def _lead_rows(c, inner, params, grain, file):
    """[(value of the first column of the grain, its rows)], kept for the copy; None = not a query this can count."""
    g = _GROUPS.match(inner)
    if not g or "?" in g[1] or g[3] != ", ".join(grain):
        return None
    where = g[2] or ""
    return _kept((file, "lead", where, g[3], json.dumps(params, default=str)), lambda: c.execute(
        f"SELECT {grain[0]}, COUNT(DISTINCT hash({g[3]})) FROM {T}{where} GROUP BY 1 ORDER BY 1", params).fetchall())


def _lead_page(c, inner, m, params, grain, file):
    """A page sorted by the first column of the grain (the store), as (the query on the stores of the page alone, its params, the offset within
    them, the number of all rows); None = another sort, or a filter on the figures. 29-Dec-2026 (Nikhil: ST-MJ-GRID-REPORT "taking loading
    time"): only the rows of each store are counted over the whole copy, once; the page then reads a store or two of 513."""
    lead = grain[0]
    o = re.match(r'"?%s"? (ASC|DESC) NULLS LAST(?:,|$)' % lead, m[4])
    each = _lead_rows(c, inner, params, grain, file) if o and not m[3] else None
    if not each or any(x[0] is None for x in each):
        return None
    first, last, at, pick, before = int(m[6]), int(m[6]) + int(m[5]), 0, [], 0
    for v, n in each if o[1] == "ASC" else reversed(each):
        if at + n <= first:
            before = at + n
        elif at < last:
            pick.append(v)
        at += n
    if not pick:
        return None
    return inner.replace(T, f"(SELECT * FROM {T} WHERE {lead} IN ({', '.join('?' * len(pick))}))"), pick + params, first - before, at


_PAGE = re.compile(r"SELECT \*(, COUNT\(\*\) OVER \(\) AS _N)? FROM \((.+)\)((?: WHERE .+?)?) ORDER BY (.+?) LIMIT (\d+) OFFSET (\d+)", re.S)


def _page(c, q, params, spec, file=None):
    """A page of a grouped report in two steps, as (names, rows), or None when the query is not one. First only the rows of the page (DuckDB
    leaves out the columns nobody asked for), then all columns of those rows alone. spec["page"] = (the columns its rows are grouped by,
    the leading ones that its shares are worked out within): those groups are read whole, so a share is that of the full report.
    spec["count_apart"] (29-Dec-2026, ST-MJ-GRID-REPORT: 1.8 crore rows): the count is a query of its own, kept for the next pages of the copy `file`;
    beside each row it took 2 - 3 times as long."""
    m = _PAGE.fullmatch(q.strip())
    if not m or not spec.get("page") or int(m[5]) > 2000:
        return None
    (grain, part), apart = spec["page"], spec.get("count_apart")
    inner = m[2]
    if (not inner.endswith(" GROUP BY " + ", ".join(grain)) or inner.count(T) != 1 or q.count("?") != len(params)
            or any(not (o + ",").startswith("PARTITION BY " + ", ".join(part) + ",") for o in re.findall(r"OVER \(([^()]*)\)", inner))):
        return None
    if apart and (got := _lead_page(c, inner, m, params, grain, file)):
        inner_k, params_k, offset, n = got
    else:
        inner_k, params_k, offset, n = inner, params, m[6], None
    keys = c.execute(f"SELECT {', '.join(grain)}{'' if apart else ', COUNT(*) OVER () AS _N'} FROM ({inner_k}){m[3]} ORDER BY {m[4]} LIMIT {m[5]} OFFSET {offset}", params_k).fetchall()
    if not keys or any(v is None for k in keys for v in k):
        return None
    if apart:
        if n is None and not m[3] and (each := _lead_rows(c, inner, params, grain, file)):
            n = sum(x[1] for x in each)
        if n is None:
            n = _kept((file, "page", inner, m[3], json.dumps(params, default=str)),
                      lambda: c.execute(f"SELECT COUNT(*) FROM ({inner}){m[3]}", params).fetchone()[0])
        keys = [(*k, n) for k in keys]

    def among(cols, vals):
        text = lambda v: "'" + str(v).replace("'", "''") + "'"   # noqa: E731
        return f"({', '.join(cols)}) IN ({', '.join('(' + ', '.join(map(text, v)) + ')' for v in sorted(vals))})"
    some = f"(SELECT * FROM {T} WHERE {among(part[:1], {k[:1] for k in keys})} AND {among(part, {k[:len(part)] for k in keys})})"
    c.execute(f"SELECT *{f', {keys[0][-1]}::BIGINT AS _N' if m[1] else ''} FROM ({inner.replace(T, some)}) WHERE {among(grain, {k[:-1] for k in keys})}"
              f" ORDER BY {m[4]}", params[:inner.count("?")])
    return [d[0] for d in c.description], c.fetchall()


_GPAGE = re.compile(r'SELECT \*, COUNT\(\*\) OVER \(\) AS _N((?:, SUM\("\w+"\) OVER \(\) AS "\w+")*) FROM \((.+)\)((?: WHERE .+?)?)'
                    r" ORDER BY (.+?) LIMIT (\d+) OFFSET (\d+)", re.S)
_GROUPS = re.compile(r"^(.*) FROM " + T + r"( WHERE .+)? GROUP BY (\w+(?:, \w+)*)\)?$", re.S)
_COUNTS = collections.OrderedDict()      # (the copy, the rows asked) -> their count and the tiles: the same for every page


def _group_page(c, q, params, file):
    """A page of any grouped report as (names, rows), or None when the query is not one. 29-Dec-2026 (Nikhil: Rolling Gap by store and
    maj-cat, 28.99 lakh rows, 6.5 s a page): every page worked out all columns of all groups. Now the keys of the page's rows come
    first (DuckDB leaves out what the sort does not need), then the columns of those rows alone; the count is kept for the next pages."""
    m = _GPAGE.fullmatch(q.strip())
    g = m and _GROUPS.match(m[2])
    if not g or m[2].count(T) != 1 or " OVER " in m[2] or q.count("?") != len(params):
        return None
    tiles, inner, where, order, limit, offset = m.groups()
    grain, own = g[3].split(", "), inner.count("?")
    # the number of different values of a column grouped by is 1 (0 when it is blank); DuckDB counts them all, sorted by it or not
    inner = re.sub(r"COUNT\(DISTINCT (\w+)\)", lambda x: f"CAST({x[1]} IS NOT NULL AS BIGINT)" if x[1] in grain else x[0], inner)
    key = (file, tiles, inner, where, json.dumps(params, default=str))
    n = _COUNTS.get(key)
    if n is None:
        n = c.execute(f"SELECT COUNT(*){tiles.replace(' OVER ()', '')} FROM ({inner}){where}", params).fetchone()
        with _LOCK:
            _COUNTS[key] = n
            while len(_COUNTS) > 500:
                _COUNTS.popitem(last=False)
    same = " AND ".join(f"{T}.{x} IS NOT DISTINCT FROM fc_k.{x}" for x in grain)
    some = f"(SELECT * FROM {T} SEMI JOIN fc_k ON {same})"
    c.execute(f"WITH fc_k AS MATERIALIZED (SELECT {', '.join(grain)} FROM ({inner}){where} ORDER BY {order} LIMIT {limit} OFFSET {offset})"
              f" SELECT * FROM ({inner.replace(T, some)}) ORDER BY {order}", params + params[:own])
    names = [d[0] for d in c.description]
    return names + ["_N"] + re.findall(r'AS "(\w+)"', tiles), [tuple(x) + tuple(n) for x in c.fetchall()]


def _closing(q, at):
    """The place of the bracket that closes the one at `at`."""
    depth = 0
    for i in range(at, len(q)):
        depth += (q[i] == "(") - (q[i] == ")")
        if not depth:
            return i
    return len(q)


def _distinct_apart(c, q, params, columns):
    """A total with its SUM(DISTINCT ...) worked out beforehand, or the query as it is. 29-Dec-2026 (ST-MJ-GRID-REPORT: 46 s, 8 s without them): the
    DCs' stock columns looked for different values among all rows, once for each. Here from the one list of the different rows of `columns` (the
    copy's own) they use, which gives the same sums."""
    sel, _from, tail = q.partition(f" FROM {T}")
    outer, i = "", 0
    while i < len(tail):   # what stands outside brackets
        i = _closing(tail, i) + 1 if tail[i] == "(" else (outer := outer + tail[i]) and i + 1
    if "?" in sel or "'" in outer or not sel.startswith("SELECT ") or outer and not outer.startswith(" WHERE ") or re.search(r"GROUP BY|ORDER BY|LIMIT|UNION", outer):
        return q
    exprs = list(dict.fromkeys(sel[m.start():_closing(sel, m.start() + 3) + 1] for m in re.finditer(r"SUM\(DISTINCT ", sel)))
    names = {x for e in exprs for x in re.findall(r"\b[A-Za-z_]\w*\b(?!\()", e)} - {"DISTINCT", "AS", "BIGINT", "IS", "NULL"}
    if not exprs or not names <= set(columns):
        return q
    got = c.execute(f"SELECT {', '.join(f'({e})::VARCHAR' for e in exprs)} FROM (SELECT DISTINCT {', '.join(sorted(names))} FROM {T}{tail})", params).fetchone()
    for e, v in zip(exprs, got):
        sel = sel.replace(e, "NULL::HUGEINT" if v is None else f"'{v}'::HUGEINT")
    return f"{sel} FROM {T}{tail}"

_AGG = re.compile(r"\b(?:SUM|MAX|MIN|COUNT|AVG|ANY_VALUE|GROUPING)\(", re.I)
_WORD = re.compile(r"(?<![\w.\"'])[A-Za-z_]\w*(?!\w*\()")


def _outside(q, start, words):
    """[(place, word)] of the `words` in q from `start` on that stand outside brackets and quotes, up to the bracket that closes the part."""
    out, i, pat = [], start, re.compile("|".join(words))
    while i < len(q) and q[i] != ")":
        if q[i] == "(":
            i = _closing(q, i) + 1
        elif q[i] == "'":
            i = q.index("'", i + 1) + 1
        elif m := pat.match(q, i):
            out.append((i, m[0]))
            i = m.end()
        else:
            i += 1
    return out, i


def _apart(q, params, columns, ids=()):
    """(query, params) with the same answer as q, its SUM(DISTINCT ...) worked out apart. 31-Dec-2026 (ALC-ST-GEN-CLR-REPORT: 120 of them on 1.25 crore rows, by segment:
    out of memory): figures that share columns (a maj-cat's, a range segment's ...) are added up from the list of their own different rows, which is short,
    and joined to the other figures by the columns grouped by. ids = the columns that number what is counted: such a number decides the figures beside it, so
    it alone is looked at, not every figure. Works for a total, a GROUP BY and GROUPING SETS ((x), ()); anything else stays as it is."""
    at = q.find(f" FROM {T}")
    head = [m for m in re.finditer(r"SELECT ", q[:at]) if q.count("(", m.end(), at) == q.count(")", m.end(), at)] if at > 0 else []
    if not head:
        return q, params
    start = head[-1].start()
    sel, after = q[start + 7:at], at + len(f" FROM {T}")
    marks, end = _outside(q, after, (" GROUP BY ", " ORDER BY ", " LIMIT ", " UNION ", " HAVING ", " QUALIFY ", " JOIN ", ","))
    group = [p for p, w in marks if w == " GROUP BY "]
    end = min([p for p, w in marks if w in (" ORDER BY ", " LIMIT ")] + [end])
    where = q[after:group[0] if group else end]
    if "SUM(DISTINCT " not in sel or "?" in sel or "OVER (" in sel or {w for _p, w in marks} & {" UNION ", " HAVING ", " QUALIFY ", " JOIN "} or where and not where.startswith(" WHERE "):
        return q, params
    by, keys, sets = q[group[0] + 10:end] if group else "", [], False
    if by:
        if m := re.fullmatch(r"GROUPING SETS \(\((.+)\), \(\)\)", by):
            keys, sets = [m[1]], True
        else:
            cuts = [group[0] + 10] + [p for p, w in marks if w == "," and p > group[0] and p < end] + [end]
            keys = [q[x:y].strip(" ,") for x, y in zip(cuts, cuts[1:])]
    plain = {k for k in keys if re.fullmatch(r"\w+", k)}
    names_in = lambda text: {x for x in _WORD.findall(re.sub(r"'[^']*'", "''", text))} & set(columns)   # noqa: E731
    base = set().union(*map(names_in, keys)) if keys else set()
    if any(k.isdigit() for k in keys) or any(not names_in(k) for k in keys):
        return q, params
    out, i, mine, sums = "", 0, [], []      # the SELECT list with each aggregate replaced by its place below
    while m := _AGG.search(sel, i):
        e = sel[m.start():_closing(sel, m.end() - 1) + 1]
        box = sums if e.startswith("SUM(DISTINCT ") else mine
        if e not in box:
            box.append(e)
        out += sel[i:m.start()] + f"\x00{'x' if box is sums else 'a'}{box.index(e)}\x00"
        i = m.start() + len(e)
    out += sel[i:]
    for n, k in enumerate(keys):
        if k not in plain:
            out = out.replace(k, f"fc_m.J{n}")
    if names_in(re.sub(r" AS \w+", "", out)) - plain:
        return q, params
    packs = []      # [(columns, places in sums)]: figures without a common column apart
    for n, e in enumerate(sums):
        names, places = names_in(e), [n]
        if not names:
            return q, params
        for other in [x for x in packs if x[0] & names]:
            packs.remove(other)
            names, places = names | other[0], other[1] + places
        packs.append((names, places))
    ks = [f"{k} AS J{n}" for n, k in enumerate(keys)] + ([f"GROUPING({keys[0]}) AS JG"] if sets else [])
    tail = f" GROUP BY {by}" if by else ""
    joins = [f"J{n}" for n in range(len(keys))] + (["JG"] if sets else [])
    sql = f"(SELECT {', '.join(ks + sorted(plain) + [f'{e} AS A{n}' for n, e in enumerate(mine)] or ['1'])} FROM {T}{where}{tail}) fc_m"
    for p, (names, places) in enumerate(packs):
        one = names & set(ids)
        rows = (f"SELECT {', '.join([*sorted(base | one), *(f'ANY_VALUE({x}) AS {x}' for x in sorted(names - one - base))])} FROM {T}{where} GROUP BY {', '.join(sorted(base | one))}"
                if len(one) == 1 else f"SELECT DISTINCT {', '.join(sorted(names | base))} FROM {T}{where}")
        sql += (f" LEFT JOIN (SELECT {', '.join(ks + [f'{sums[n]} AS X{n}' for n in places])} FROM ({rows}){tail}) fc_{p}"
                f" ON {' AND '.join(f'fc_m.{j} IS NOT DISTINCT FROM fc_{p}.{j}' for j in joins) or 'TRUE'}")
        for n in places:
            out = out.replace(f"\x00x{n}\x00", f"fc_{p}.X{n}")
    out = re.sub(r"\x00a(\d+)\x00", r"fc_m.A\1", out)
    lead, own = q[:start].count("?"), where.count("?")
    params = params[:lead] + params[lead:lead + own] * (1 + len(packs)) + params[lead + own:]
    return f"{q[:start]}SELECT {out} FROM {sql}{q[end:]}", params


def _answer(ex, name, read, sql, params):
    try:
        cur, q, plan = check(ex, name, read, sql, params, ex.fast_spec.get("wait", 3))
    except Miss:
        return None
    info = cur["info"]
    _TL.at = _ist(info["build_id"])
    if plan:
        _TL.at = f"{_TL.at}, PR/PO and plan {datetime.datetime.fromtimestamp(info['plan_at'], _IST):%H:%M} IST"
    c = cur["conn"].cursor()
    try:
        c.execute("SET late_materialization_max_rows=1000")   # find a page's 200 rows first, then read their columns
        c.execute(f"SET TimeZone='{info['tz']}'")             # times as Snowflake's session gives them
        if ex.fast_spec.get("apart") and "SUM(DISTINCT " in q:
            q, params = _apart(q, list(params or []), [r[0] for r in _kept((info.get("file"), "columns"), lambda: c.execute(f"DESCRIBE {T}").fetchall())], ex.fast_spec["apart"])
        got = _page(c, q, list(params or []), ex.fast_spec, info.get("file")) or _group_page(c, q, list(params or []), info.get("file"))
        if got:
            return got
        if ex.fast_spec.get("count_apart") and "SUM(DISTINCT " in q:
            q = _distinct_apart(c, q, list(params or []), info.get("wide") or ())
        c.execute(q, list(params or []))
        return [d[0] for d in c.description], c.fetchall()
    finally:
        c.close()


# ── building ──
class Stopped(Exception):
    """The table was switched off while its copy was being made."""


def _say(name, text, pct=None):
    """How far the copy is: the job's history and the page. Raises Stopped when the table is no longer switched on."""
    _STATE["at"] = text
    if not enabled(name):
        raise Stopped(f"{name} was switched off")
    if text.split(":")[0] != _STATE.get("said") or time.time() - _STATE.get("said_at", 0) > 3:
        _STATE.update(said=text.split(":")[0], said_at=time.time())
        store.mark(name, state="copying", note=text, pct=pct)


def _download(cur, sql, folder, name, workers=6, key=""):
    """The query's result as parquet files, one per result batch. A download that was finished before the server restarted is used again when
    the query and `key` (the versions of its tables) are the same; an unfinished one is not: its parts may be cut differently next time."""
    from concurrent.futures import ThreadPoolExecutor

    import pyarrow as pa
    import pyarrow.parquet as pq
    done, key = folder / "done.json", hashlib.sha256((key + sql).encode()).hexdigest()
    try:
        old = json.loads(done.read_text(encoding="utf-8"))
        if old["key"] == key and len(list(folder.glob("*.parquet"))) == old["files"]:
            return old["rows"]
    except (OSError, ValueError, KeyError):
        pass
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    cur.execute(sql)
    batches = cur.get_result_batches()

    def typ(t):   # a batch's number type depends on its own values: one type for all
        return pa.int64() if pa.types.is_integer(t) else pa.float64() if pa.types.is_decimal(t) or pa.types.is_floating(t) else t

    def one(i):
        tb = batches[i].to_arrow()
        if not tb.num_rows:
            return 0
        tb = tb.cast(pa.schema([pa.field(f.name, typ(f.type)) for f in tb.schema]))
        pq.write_table(tb, folder / f"{i:06d}.parquet", compression="zstd")
        return tb.num_rows
    n = 0
    with ThreadPoolExecutor(workers) as tp:
        try:
            for i, k in enumerate(tp.map(one, range(len(batches))), 1):
                n += k
                _say(name, f"{folder.name}: {i} of {len(batches)} parts downloaded", 100 * i // len(batches))
        except BaseException:
            tp.shutdown(wait=False, cancel_futures=True)   # not the hundreds of parts still to come
            raise
    done.write_text(json.dumps({"key": key, "rows": n, "files": len(list(folder.glob("*.parquet")))}), encoding="utf-8")
    return n


def _versions(read, tables):
    return signature(read, tables[0], tables[1:])[0] if tables else {}


def _plan_due(old, limit):
    """The plan columns are taken again when they reach half of the age allowed (nothing is downloaded while their tables are the same)."""
    return bool(limit) and time.time() - old.get("plan_at", 0) >= limit * 30


def _write(slug, info):
    tmp = _dir() / f"{slug}.json.new"
    tmp.write_text(json.dumps(info), encoding="utf-8")
    os.replace(tmp, _dir() / f"{slug}.json")


def build(ex, name, read, connect, where="", force=False):
    """Download the table and make its copy, then point the servers to it. `where` is for tests only."""
    spec, slug, d = ex.fast_spec, _slug(name), _dir()
    sig, age = signature(read, name, _others(spec))
    old = {}
    try:
        old = json.loads((d / f"{slug}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    wide, plan_at = getattr(ex, "copy_wide", None), time.time()
    if not force and old.get("sig") == sig and (d / str(old.get("file"))).exists() and (not wide or old.get("v") == FORMAT):
        if not (spec.get("plan") and _plan_due(old, store.config().plan_min)):
            return {"table": name, "up_to_date": True}
        if _versions(read, spec["plan"]) == old.get("plan_sig"):
            _write(slug, dict(old, plan_at=plan_at))
            return {"table": name, "up_to_date": True, "plan": "unchanged"}
    elif not force and age < SETTLE_MIN:
        return {"table": name, "waiting": f"changed {age} min ago"}
    d.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(d).free / 1e9
    if free < MIN_FREE_GB:
        raise RuntimeError(f"only {free:.0f} GB free in {d} - {MIN_FREE_GB} GB needed")
    _say(name, "asking Snowflake")
    t0, work = time.time(), d / f"{slug}.work"
    shutil.rmtree(work / "tmp", ignore_errors=True)
    work.mkdir(exist_ok=True)   # a finished download of a run that a restart cut short is still here
    file = f"{slug}.{time.time_ns()}.duckdb"
    sides = {table: f"fast_s{i}" for i, (table, _cols) in enumerate(spec.get("sides") or [])}
    main, helpers, plan = spec.get("main") or f"SELECT * FROM {spec['base']}", set(), set()
    if wide:   # Snowflake works the layout's columns out, on the table as the explorer reads it (its own names, the store fields)
        text, helpers, plan = wide(spec.get("joined") or spec["src"])
        if helpers:
            main = f"SELECT * FROM {text}"
    plan_sig = _versions(read, spec["plan"]) if plan else {}
    build_id = str(ex.meta_fn(False)["ready"]["build_id"]) if name in VIRTUAL else None   # read again by copy_wide just now
    key = json.dumps([sig, plan_sig], sort_keys=True)
    try:
        conn = connect(compute=True)
        try:
            tz = conn.cursor().execute("SHOW PARAMETERS LIKE 'TIMEZONE' IN SESSION").fetchall()[0][1]
            if not re.match(r"^[A-Za-z_/+\-0-9]+$", tz):
                raise RuntimeError(f"unexpected time zone {tz!r}")
            n = _download(conn.cursor(), main + where, work / "main", name, key=key)
            if spec["area"]:
                _download(conn.cursor(), f'SELECT ST_CD, MAJ_CAT, "L7D TTL-AREA", "L30D TTL-AREA", "MTD TTL-AREA" FROM {spec["area"]}', work / "area", name, key=key)
            for i, (table, cols) in enumerate(spec.get("sides") or []):
                _download(conn.cursor(), f"SELECT {cols} FROM {table}", work / f"helper-{i + 1}", name, key=key)
        finally:
            conn.close()
        if not n:
            raise RuntimeError(f"{name} is empty")
        t1 = time.time()
        _say(name, "building the copy")
        c = _connect(d / file, False)
        try:
            c.execute(f"SET temp_directory='{(work / 'tmp').as_posix()}'")
            c.execute("SET preserve_insertion_order=false")
            for m in _MACROS:
                c.execute("CREATE MACRO " + m)   # kept in the file: every reader's cursor sees them
            c.execute(f"CREATE TEMP VIEW fc_main AS SELECT * FROM read_parquet('{(work / 'main').as_posix()}/*.parquet')")
            q = (spec["full"].replace(spec["src"], "fc_main") if helpers else spec["full"]).replace(spec["base"], "fc_main")
            if spec["area"]:
                c.execute(f"CREATE TEMP VIEW fc_area AS SELECT * FROM read_parquet('{(work / 'area').as_posix()}/*.parquet')")
                q = q.replace(spec["area"], "fc_area")
            order = spec.get("order") or [x for x in ("ST_CD", "MAJ_CAT") if x in spec["cols"]]
            c.execute(f"CREATE TABLE {T} AS SELECT * FROM {_duck(q)}" + (" ORDER BY " + ", ".join(order) if order else ""))
            for i, (table, mine) in enumerate(sides.items()):
                c.execute(f"CREATE TABLE {mine} AS SELECT * FROM read_parquet('{(work / f'helper-{i + 1}').as_posix()}/*.parquet')")
            got = c.execute(f"SELECT COUNT(*) FROM {T}").fetchone()[0]
            if got != n:
                raise RuntimeError(f"{got} rows built from {n} downloaded")
            types = [(r[0], str(r[1]).upper()) for r in c.execute(f"DESCRIBE {T}").fetchall()]
            text = [x for x, t in types if t == "VARCHAR"]
            ok = c.execute("SELECT " + ", ".join(f'COALESCE(BOOL_AND("{x}" = TRIM("{x}")), TRUE)' for x in text) + f" FROM {T}").fetchone() if text else ()
            c.execute("CHECKPOINT")
        finally:
            c.close()
        info = {"file": file, "sig": sig, "tz": tz, "build_id": build_id or sig[".".join(name.split(".")[-2:])], "rows": n, "area": spec["full"] != spec["src"], "sides": sides,
                "v": FORMAT if helpers or not wide else 0, "wide": sorted(helpers), "plan": sorted(plan), "plan_at": plan_at, "plan_sig": plan_sig,
                "trimmed": [x for x, y in zip(text, ok) if y], "stamps": [x for x, t in types if t.startswith("TIME")],
                "download_s": round(t1 - t0), "build_s": round(time.time() - t1), "mb": round((d / file).stat().st_size / 1e6),
                "made_at": time.strftime("%Y-%m-%d %H:%M:%S")}
        _say(name, "finishing")
        _write(slug, info)
    except BaseException:
        (d / file).unlink(missing_ok=True)
        raise
    finally:
        shutil.rmtree(work, ignore_errors=True)
    _remove(slug, keep=file)
    return {"table": name, **{k: info[k] for k in ("rows", "download_s", "build_s", "mb")}}


def _remove(slug, keep=None) -> bool:
    """Delete a table's copies (all but `keep`). False while a server process still has one open (Windows)."""
    left = False
    if not keep:
        shutil.rmtree(_dir() / f"{slug}.work", ignore_errors=True)
    for f in _dir().glob(f"{slug}.*.duckdb*"):   # and DuckDB's .wal
        if not keep or not f.name.startswith(keep):
            try:
                f.unlink()
            except OSError:
                left = True
    return not left


def _deletes(wait=0):
    """The copies to delete ("Delete copy" on the page). The web processes let go of a copy within 35 seconds of OFF."""
    end = time.time() + wait
    while todo := store.deletes():
        for n in todo:
            try:
                (_dir() / f"{_slug(n)}.json").unlink(missing_ok=True)
            except OSError:   # being read just now: next time
                continue
            if _remove(_slug(n)):
                store.deleted(n)
        if time.time() >= end:
            return
        time.sleep(5)


def _info(name):
    try:
        x = json.loads((_dir() / f"{_slug(name)}.json").read_text(encoding="utf-8"))
        return {k: x.get(k) for k in ("rows", "mb", "build_id", "made_at", "download_s", "build_s", "sig", "plan_at", "plan")}
    except (OSError, ValueError):
        return None


def _one(name) -> dict:
    """Check one table, copy it when needed, and note how it went."""
    from . import mis_sf_table as sft
    _STATE.update(at="checking the table", said=None)
    asked = store.requested(name)
    try:
        got = build(explorer(name), name, sft._read, sft._connect, force=asked is not None)
        if got.get("waiting"):
            store.mark(name, state="waiting", note=f"the table {got['waiting']}: it may still be loading", pct=None, info=_info(name))
        else:   # copied, or up to date - then an older failure is over too
            store.mark(name, state="ready", note=None, pct=None, error=None, info=_info(name))
        return got
    except Stopped as e:
        store.mark(name, state="ready" if _info(name) else "new", note=None, pct=None)
        return {"table": name, "stopped": str(e)}
    except Exception as e:   # noqa: BLE001 - one table must not stop the others; Snowflake answers meanwhile
        log.exception("fast copy of %s failed", name)
        text = re.sub(r"\?\S+", "?...", str(getattr(e, "detail", None) or e))   # a download address carries its access key after the "?"
        out = {"table": name, "error": f"{type(e).__name__}: {text[:300]}", "stopped_at": _STATE["at"]}
        store.mark(name, state="failed", note=None, pct=None, error=f"{text[:300]} (at: {_STATE['at']})", info=_info(name))
        return out
    finally:   # not reached when the server is restarted: the request is served after it
        if asked is not None:
            store.request_done(name, asked)


def _late(name) -> bool:
    """Its plan columns are due again (while other tables were copied)."""
    info = _info(name) or {}
    return bool(info.get("plan")) and _plan_due(info, store.config().plan_min) and time.time() - _TRIED.get(name, 0) > 300


_TRIED: dict = {}                       # table -> when it was last checked: a failing one must not be tried in a circle


def refresh() -> dict:
    """Make the copies that are missing or older than their table; what the page asks for meanwhile is done in the same run."""
    out, done = [], set()
    store.unstick()
    while True:
        _deletes()
        store.forget()
        on, asked = names(), store.requests()
        # a report of many tables last: they are loaded one after the other, and its copy takes long
        todo = sorted(on & asked) or sorted(n for n in on & done if _late(n)) or sorted(on - done, key=lambda n: ("V2RETAIL." + n in VIRTUAL, n))
        if not todo:
            break
        if todo[0] in done and len(out) > 50:   # never an endless run
            break
        done.add(todo[0])
        _TRIED[todo[0]] = time.time()
        out.append(_one("V2RETAIL." + todo[0]))
    _deletes(wait=60)
    return {"copies": out}


_RUN = threading.Lock()
_STATE = {"at": None, "last": None}     # how far the running copy is / how the last one ended: shown in the job's history


def tick() -> dict:
    """Worker job: starts the refresh in a thread and returns at once."""
    store.forget()
    try:
        free = round(shutil.disk_usage(_dir().anchor).free / 1e9)
    except OSError:
        free = None
    store.heartbeat(str(_dir()), free)
    if not names() and not store.deletes():
        return {"off": True}
    if not _RUN.acquire(blocking=False):
        return {"running": _STATE["at"]}

    last = _STATE["last"]

    def go():
        try:
            _STATE.update(at="starting", last=None)
            _STATE["last"] = refresh()["copies"]
            log.info("fast copy: %s", _STATE["last"])
        except BaseException as e:   # noqa: BLE001
            _STATE["last"] = f"{type(e).__name__} at {_STATE['at']}"
            raise
        finally:
            _RUN.release()
    threading.Thread(target=go, name="fast-copy", daemon=True).start()
    return {"started": True, "last": last}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(json.dumps(refresh(), indent=1) if names() else "No table is switched on (MIS workspace > Fast Copy).")
