"""Deploy DO PEND RPT Snowflake objects (do_pend_sql.sql) as DATA_PLATFORM_ADMIN (owner of the MSA DO-scan tasks)."""
import sys, re, time
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h
c = h.SF().cur
c.execute("USE WAREHOUSE COMPUTE_WH")
s = open("do_pend_sql.sql", encoding="utf-8").read()
s = "\n".join(l for l in s.splitlines() if not l.strip().startswith("--"))
a = s.index("create or replace procedure"); b = s.index("$$;", a) + 2
stmts = [s[a:b]] + [x for x in re.split(r";\s*\n", s[b + 1:]) if x.strip()]
for st in stmts:
    t = time.time()
    c.execute(st)
    r = c.fetchone() if c.description else None
    print("OK %.0fs" % (time.time() - t), st.strip().splitlines()[0][:80], r)
