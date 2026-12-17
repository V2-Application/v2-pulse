import sys, json, collections
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
from build_bulk_bin_report import sap_call
F=["WERKS","ZLRNO","EXIDV","ZEXIDV","VBELN","ERDAT","ERZET","PGI","INV","ERLKZ","VBELN_VF","SNO","TNAME","DRNAM","DRIVER_NAME","ZMOB","PALETTE"]
rows=[];off=0
while True:
    r=sap_call("sap_read_table",{"table":"ZWM_HU_PGI","env":"prod","fields":F,"where":"ERDAT >= '20261007'","limit":20000,"offset":off})["rows"]
    rows+=r
    if len(r)<20000: break
    off+=20000
json.dump(rows,open("pgi_7d.json","w"))
print(len(rows))
c=collections.Counter(r["ERDAT"] for r in rows); print(sorted(c.items()))
print("ERZET 000000:",sum(r["ERZET"]=="000000" for r in rows))
print("PGI:",collections.Counter(r["PGI"] for r in rows),"INV:",collections.Counter(r["INV"] for r in rows),"ERLKZ",collections.Counter(r["ERLKZ"] for r in rows))
print("TNAME:",collections.Counter(r["TNAME"] for r in rows).most_common(15))
print("WERKS:",collections.Counter(r["WERKS"] for r in rows).most_common(40))
# vehicle-SNO relation
v=collections.defaultdict(set)
for r in rows: v[r["ZLRNO"]].add(r["SNO"])
print("vehicles",len(v),"multi-SNO",sum(len(s)>1 for s in v.values()))
s=collections.defaultdict(set)
for r in rows: s[r["SNO"]].add(r["ZLRNO"])
print("SNOs",len(s),"multi-veh SNO",[(k,len(x)) for k,x in s.items() if len(x)>1][:10])
print("dup EXIDV", len(rows)-len({r['EXIDV'] for r in rows}))
