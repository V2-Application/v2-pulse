import sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h
sf = h.SF()
sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE"); sf.cur.execute("USE SECONDARY ROLES ALL")
for s in sys.stdin.read().split(";;"):
    if not s.strip(): continue
    try:
        sf.cur.execute(s)
        print([d[0] for d in sf.cur.description])
        for r in sf.cur.fetchmany(60): print(r)
    except Exception as e: print("ERR", e)
    print("----")
