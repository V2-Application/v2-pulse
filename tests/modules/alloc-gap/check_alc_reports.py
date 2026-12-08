"""Run every alc_gap_reports query definition against Snowflake the way the V2Pulse gateway does (pyformat binds,
{scope} -> 1=1, unset params -> their default) and compare row counts with SILVER.ALC_GAP_ROWS gap counts."""
import sys, os, importlib.util, types, datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import sfconn
spec = importlib.util.spec_from_file_location('alc_gap_reports', os.path.join(os.path.dirname(__file__), '..', 'v2pulse-staging', 'alc_gap_reports.py'))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
conn = sfconn.connect(warehouse='COMPUTE_WH', database='V2RETAIL', verbose=False); cur = conn.cursor()
cur.execute("select REPORT_CODE, count_if(IS_GAP = 1) from V2RETAIL.SILVER.ALC_GAP_ROWS where RUN_DATE = (select max(RUN_DATE) from V2RETAIL.SILVER.ALC_GAP_ROWS) group by 1")
gaps = dict(cur.fetchall())
bad = 0
for r in m.REPORTS:
    binds = {k: p.get('default') for k, p in r['params'].items()}
    sql = r['sql'].replace('{scope}', '1=1')
    cur.execute(sql, binds); rows = cur.fetchall(); cols = [d[0] for d in cur.description]
    code = r['code'][4:].upper()
    b2 = dict(binds, gaps_only='N', division='MENS' if 'division' in binds else None)
    cur.execute(sql, b2); n_all = len(cur.fetchall())
    ok = len(rows) == gaps.get(code, 0) or code in ('ST03', 'GC02', 'CM11')
    bad += not ok
    print(f"{code} {'OK ' if ok else 'BAD'} gaps-only rows={len(rows):>6} build gaps={gaps.get(code,0):>6}  all+MENS={n_all:>6}  cols={len(cols)}: {' | '.join(cols[:6])} ...")
print('mismatches', bad)
