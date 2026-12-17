"""Run rdc_grc.sql (+ optional pulse views) on Snowflake as PROGRAMMER_DEV_ROLE. Usage: python run_sql.py <file.sql> [--test]"""
import os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402  (SF key-pair connection)

sf = h.SF()
sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
sf.cur.execute("USE SECONDARY ROLES ALL")
sql = open(sys.argv[1], encoding="utf-8").read()
if "--test" in sys.argv:   # body of the dynamic table as a plain query
    body = sql[sql.index("\nAS\n") + 4:]
    for r in sf.q(f"""SELECT RDC_CODE, GRC_TYPE, COUNT(*) n, COUNT(DISTINCT MAT_DOC) docs, SUM(NET_QTY) q,
                       ROUND(SUM(NET_VALUE)/1e7, 2) cr, COUNT(GATE_ENTRY_NO) ge, COUNT(DIVISION) has_div, COUNT(VENDOR_NAME) has_vendor
                      FROM ({body}) GROUP BY ALL ORDER BY 1, 2"""):
        print(r)
else:
    for st in [s for s in sql.split(";\n") if s.strip()]:
        sf.cur.execute(st)
        print("OK", st.strip().splitlines()[0][:100])
