import sys
sys.argv = ["x", "none", "none"]
exec(open("harness.py", encoding="utf-8").read().split('if __name__ == "__main__":')[0])
from pulse.data import gateway
gateway._execute = lambda sql, binds, max_rows, c: sfq.query(conn("work"), sql, binds, max_rows=max_rows)
code = "prgrc_rag"
with db.tx() as cur:
    cur.execute("select * from bi.dataset where code = %s", (code,)); d = cur.fetchone()
    cur.execute("delete from data.query_cache")
q, ctx = bi.Query(dataset=code, dims=[], measures=[d["measures"][0]["key"]], limit=1), _ctx("ALL")
def who():
    with db.tx() as cur:
        cur.execute("select query_code from data.query_log order by id desc limit 1"); return cur.fetchone()["query_code"]
mart._forget(code); r = bi.run_query(d, q, ctx); print("1 normal           ->", who(), r["rows"])
# stale: the sync stopped 40 minutes ago
with db.tx() as cur:
    cur.execute("update mart.dataset set checked_at = now() - interval '40 minutes' where code = %s", (code,))
    cur.execute("delete from data.query_cache")
mart._forget(code); r = bi.run_query(d, q, ctx); print("2 sync stopped     ->", who(), r["rows"])
with db.tx() as cur:
    cur.execute("update mart.dataset set checked_at = now() where code = %s", (code,))
# broken copy: rename the table away under it
import psycopg
with psycopg.connect("postgresql://postgres@127.0.0.1:55441/pulse_ref", autocommit=True) as c:
    c.execute('alter table mart.ds_prgrc_rag rename to ds_prgrc_rag_hidden')
for i in range(3):
    with db.tx() as cur:
        cur.execute("delete from data.query_cache")
    mart._forget(code); r = bi.run_query(d, q, ctx); print("3.%d copy broken    ->" % i, who(), r["rows"])
with db.tx() as cur:
    cur.execute("select serve, last_error from mart.dataset where code = %s", (code,)); print("   after 3 failures:", dict(cur.fetchone()))
with psycopg.connect("postgresql://postgres@127.0.0.1:55441/pulse_ref", autocommit=True) as c:
    c.execute('alter table mart.ds_prgrc_rag_hidden rename to ds_prgrc_rag')
# kill switch
with db.tx() as cur:
    cur.execute("update mart.dataset set serve = true, last_error = null where code = %s", (code,))
    cur.execute("update mart.setting set value = 'off' where key = 'serve'")
    cur.execute("delete from data.query_cache")
mart._cache["settings"] = (0.0, {}); mart._forget(code)
r = bi.run_query(d, q, ctx); print("4 serve switch off ->", who(), r["rows"])
with db.tx() as cur:
    cur.execute("update mart.setting set value = 'on' where key = 'serve'")
