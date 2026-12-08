import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import sfconn
conn = sfconn.connect(warehouse='WH_SAP_ADMIN', database='V2RETAIL')
sql = open(sys.argv[1], encoding='utf-8').read()
for cur in conn.execute_string(sql, remove_comments=True):
    print('>>', ' '.join(cur.query.split())[:90])
    if cur.description:
        for r in cur.fetchmany(20): print('   ', r[:3])
conn.close()
