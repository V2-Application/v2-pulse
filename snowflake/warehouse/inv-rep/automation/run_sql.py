"""Run a .sql file statement by statement (split on ';' at line end) as PROGRAMMER_DEV_ROLE."""
import sys, re, time
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h
sf = h.SF()
sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE"); sf.cur.execute("USE SECONDARY ROLES ALL"); sf.cur.execute("USE WAREHOUSE COMPUTE_WH")
src = open(sys.argv[1], encoding="utf-8").read() if len(sys.argv) > 1 else sys.stdin.read()
src = "\n".join(l for l in src.splitlines() if not l.strip().startswith("--"))
for s in re.split(r";\s*\n", src + "\n"):
    if not s.strip(): continue
    t = time.time()
    try:
        sf.cur.execute(s)
        print("OK %.1fs" % (time.time() - t), s.strip().splitlines()[0][:90])
        if sf.cur.description:
            print("  ", [d[0] for d in sf.cur.description])
            for r in sf.cur.fetchmany(40): print("  ", r)
    except Exception as e:
        print("ERR", s.strip().splitlines()[0][:90], "\n   ", e); sys.exit(1)
