"""Local test of Pulse Mart against a restore of the live V2Pulse database (pulse_ref on :55441) and real
Snowflake data. Usage: python harness.py load CODE[,CODE..] | replay CODE[,CODE..] [N] | sql "..." """
import json
import os
import sys
import time
import types

os.environ["PULSE_DATABASE_URL"] = "postgresql://pulse_app:pulse_app@127.0.0.1:55441/pulse_ref"
os.environ["PULSE_DATABASE_OWNER_URL"] = "postgresql://pulse_owner:pulse_owner@127.0.0.1:55441/pulse_ref"
os.environ["PULSE_ENV"] = "dev"
sys.path.insert(0, r"C:/Users/nikhil.chhokra/Projects/pulse-mart/staging")
sys.path.insert(0, r"C:/Users/nikhil.chhokra/Projects/alloc-gap")

import sfconn  # noqa: E402
from pulse import db  # noqa: E402
from pulse.data import mart, snowflake as sfq  # noqa: E402
from pulse.modules import bi  # noqa: E402

_conns = {}


def conn(kind):
    if kind not in _conns:
        c = sfconn.connect(verbose=False, warehouse=mart.NO_WAREHOUSE if kind == "meta" else "COMPUTE_WH")
        c.cursor().execute("alter session set timezone = 'UTC'")
        _conns[kind] = c
    return _conns[kind]


class _Keep:
    """Hand the sync a connection without letting it close ours."""
    def __init__(self, c):
        self.c = c

    def cursor(self):
        return self.c.cursor()

    def close(self):
        pass

    def is_closed(self):
        return False


mart._connect = lambda metadata_only: _Keep(conn("meta" if metadata_only else "work"))
if os.environ.get("MART_NIGHT"):
    mart._night = lambda: True


def load(codes):
    t0 = time.time()
    out = mart.sync(sf_meta=_Keep(conn("meta")), sf_work=_Keep(conn("work")), only=set(codes))
    print(json.dumps(out, default=str, indent=1), "%.0fs" % (time.time() - t0))
    with db.tx() as cur:
        cur.execute("select code, mode, rows, date_col, window_from, table_name, last_error, note, source_version = loaded_version cur"
                    " from mart.dataset where code = any(%s)", (list(codes),))
        for r in cur.fetchall():
            print(dict(r))


def _ctx(scope_part):
    from pulse.db import Scope
    if scope_part == "ALL" or scope_part == "-":
        sc = Scope(all=True)
    else:
        sc = Scope(all=False, sites=list(scope_part))
    return types.SimpleNamespace(scope=sc, user_id=None, scope_label=None)


def replay(codes, n=15):
    stats = {}
    for code in codes:
        with db.tx() as cur:
            cur.execute("select * from bi.dataset where code = %s", (code,))
            d = cur.fetchone()
            cur.execute("select distinct on (params::text) params from data.query_log where query_code = %s"
                        " and error is null order by params::text, ts desc limit 400", ("bi:" + code,))
            logged = [r["params"]["key"] for r in cur.fetchall()]
        st = mart.state(code)
        if not mart._usable(d, st):
            print(code, "no usable copy", st and st["mode"], st and st["last_error"])
            continue
        logged.sort(key=lambda k: json.dumps(k)[::-1])        # a spread, not only the first ones
        picked = logged[:: max(1, len(logged) // n)][:n]
        res = {"ok": 0, "mismatch": 0, "inconclusive": 0, "skipped_window": 0, "error": 0}
        sf_ms = pg_ms = 0
        for key in picked:
            try:
                q = bi.Query(**key[2])
                ctx = _ctx(key[3])
                if not bi._window_covers(d, q, st["window_from"]):
                    res["skipped_window"] += 1
                    continue
                sql, binds, cols = bi.build_query(d, q, ctx)
                t0 = time.perf_counter()
                rows, _ = sfq.query(conn("work"), sql, binds, max_rows=q.limit)
                sf_ms += (time.perf_counter() - t0) * 1000
                scols = list(rows[0].keys()) if rows else [c.lower() for c in [("d_" if c["kind"] == "dim" else "m_") + c["key"] for c in cols]]
                srows = [[mart._jsonable(r[c]) for c in scols] for r in rows]
                psql, pbinds, _ = bi.build_query(d, q, ctx, pg=mart.target(st))
                t0 = time.perf_counter()
                pcols, prows = mart.pg_query(psql, pbinds)
                pg_ms += (time.perf_counter() - t0) * 1000
                if not rows:
                    scols = pcols if not prows else scols
                v, detail = mart.compare(scols, srows, pcols, prows, truncated=len(srows) >= q.limit)
                res[v] += 1
                if v != "ok":
                    print("  ", code, v, detail, "\n     q:", json.dumps(key[2])[:300])
            except Exception as e:  # noqa: BLE001
                res["error"] += 1
                print("  ", code, "ERROR", str(e)[:300], "\n     q:", json.dumps(key[2])[:300])
        k = max(1, sum(res.values()) - res["skipped_window"])
        print(code, res, "avg sf %.0f ms, pg %.0f ms" % (sf_ms / k, pg_ms / k), flush=True)
        stats[code] = res
    return stats


if __name__ == "__main__":
    cmd, arg = sys.argv[1], sys.argv[2]
    if cmd == "load":
        load(arg.split(","))
    elif cmd == "replay":
        replay(arg.split(","), int(sys.argv[3]) if len(sys.argv) > 3 else 15)
    elif cmd == "sql":
        with db.tx() as cur:
            cur.execute(arg)
            for r in cur.fetchall():
                print(dict(r))


def e2e(code):
    """The production path: bi.run_query with shadow checks, auto-serve, then serving from the copy."""
    from pulse.data import gateway
    gateway._execute = lambda sql, binds, max_rows, c: sfq.query(conn("work"), sql, binds, max_rows=max_rows)
    with db.tx() as cur:
        cur.execute("update mart.setting set value = case key when 'shadow_min_checks' then '5' else 'on' end"
                    " where key in ('serve','auto_serve','shadow_min_checks')")
        cur.execute("update mart.dataset set serve = false where code = %s", (code,))
        cur.execute("delete from mart.shadow_check where code = %s", (code,))
        cur.execute("delete from data.query_cache")
        cur.execute("select * from bi.dataset where code = %s", (code,))
        d = cur.fetchone()
        cur.execute("select distinct on (params::text) params from data.query_log where query_code = %s and error is null"
                    " order by params::text, ts desc limit 40", ("bi:" + code,))
        keys = [r["params"]["key"] for r in cur.fetchall()]
    mart._cache["settings"] = (0.0, {})
    load([code])
    mart._forget(code)
    for i, key in enumerate(keys[:14]):
        mart._forget(code)
        q, ctx = bi.Query(**key[2]), _ctx(key[3])
        ctx.user_id = None
        try:
            r = bi.run_query(d, q, ctx)
        except Exception as e:  # noqa: BLE001
            print(i, "query error", str(e)[:120])
            continue
        mart._shadow_pool.submit(lambda: None).result()
        time.sleep(1.5)                       # let the background check finish
        with db.tx() as cur:
            cur.execute("select serve from mart.dataset where code = %s", (code,))
            serve = cur.fetchone()["serve"]
            cur.execute("select verdict, count(*) n from mart.shadow_check where code = %s group by 1", (code,))
            v = {x["verdict"]: x["n"] for x in cur.fetchall()}
            cur.execute("select query_code, cache_hit from data.query_log order by id desc limit 1")
            last = cur.fetchone()
        print(i, "rows", len(r["rows"]), "answered by", last["query_code"], "cache_hit", r["cache_hit"], "| shadow", v, "| serve", serve)


def gw_test():
    from pulse.data import gateway
    gateway._execute = lambda sql, binds, max_rows, c: sfq.query(conn("work"), sql, binds, max_rows=max_rows)
    sql = "select count(*) n from V2RETAIL.PULSE.V_BI_PRGRC_RAG"
    print("versions:", mart.versions_for(sql))
    print("unqualified:", mart.versions_for("with x as (select 1) select * from x join V2RETAIL.PULSE.V_BI_PRGRC_RAG"))
    for i in range(2):
        r = gateway.run_sql("test:gw", sql, {}, ["k"], None, cache_seconds=300)
        print("run", i, r["rows"], "cache_hit", r["cache_hit"])
    with db.tx() as cur:
        cur.execute("select round(extract(epoch from expires_at - created_at)/3600) h from data.query_cache order by created_at desc limit 1")
        print("cached for hours:", cur.fetchone()["h"])


if __name__ == "__main__" and sys.argv[1] == "e2e":
    e2e(sys.argv[2])
if __name__ == "__main__" and sys.argv[1] == "gw":
    gw_test()
