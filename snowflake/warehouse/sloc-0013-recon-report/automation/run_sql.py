import sys, time
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h
sf = h.SF()
sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE"); sf.cur.execute("USE SECONDARY ROLES ALL")
sf.cur.execute("USE WAREHOUSE COMPUTE_WH")
t = time.time()
sf.cur.execute(open(sys.argv[1], encoding="utf-8").read())
print(sf.cur.fetchall(), round(time.time() - t), "s")
