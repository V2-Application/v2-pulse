"""Run a .sql file as PROGRAMMER_DEV_ROLE; statements split on ';' at line end, but $$...$$ bodies are kept whole."""
import sys, re, time
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h
sf = h.SF()
for s in ("USE ROLE PROGRAMMER_DEV_ROLE", "USE SECONDARY ROLES ALL", "USE WAREHOUSE COMPUTE_WH"):
    sf.cur.execute(s)
src = open(sys.argv[1], encoding="utf-8").read()
src = "\n".join(l for l in src.splitlines() if not l.strip().startswith("--"))
parts, buf, inbody = [], [], False
for line in src.splitlines():
    buf.append(line)
    if line.count("$$") % 2:
        inbody = not inbody
    if not inbody and line.rstrip().endswith(";"):
        parts.append("\n".join(buf)); buf = []
if "".join(buf).strip():
    parts.append("\n".join(buf))
for s in parts:
    s = s.strip().rstrip(";")
    if not s:
        continue
    t = time.time()
    try:
        sf.cur.execute(s)
        print("OK %.1fs" % (time.time() - t), s.splitlines()[0][:90])
        if sf.cur.description and not s.lower().startswith(("insert", "create", "truncate")):
            print("  ", [d[0] for d in sf.cur.description])
            for r in sf.cur.fetchmany(40):
                print("  ", r)
    except Exception as e:
        print("ERR", s.splitlines()[0][:90], "\n   ", e); sys.exit(1)
