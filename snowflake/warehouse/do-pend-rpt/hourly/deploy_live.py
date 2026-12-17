"""Deploy do_pend_live.sql (tables + SP_REFRESH_DO_PEND_LIVE) as DATA_PLATFORM_ADMIN."""
import sys, re, time
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect
c = connect().cursor()
c.execute("select current_role(), current_warehouse()"); print(c.fetchone())
s = open("do_pend_live.sql", encoding="utf-8").read()
s = "\n".join(l for l in s.splitlines() if not l.strip().startswith("--"))
a = s.index("create or replace procedure"); b = s.index("$$;", a) + 2
stmts = [x for x in re.split(r";\s*\n", s[:a]) if x.strip()] + [s[a:b]]
for st in stmts:
    t = time.time(); c.execute(st)
    print("OK %.0fs" % (time.time() - t), st.strip().splitlines()[0][:90])
