import json, collections, datetime as dt
rows=json.load(open("pgi_7d.json"))
g=collections.defaultdict(list)
for r in rows: g[r["EXIDV"]].append(r)
d=[v for v in g.values() if len(v)>1]
print(len(d)); 
for v in d[:3]:
    for r in v: print({k:r[k] for k in ("WERKS","ZLRNO","ZEXIDV","VBELN","ERDAT","ERZET","PGI","INV","VBELN_VF","SNO")})
    print()
# diff field among dup
diff=collections.Counter()
for v in d:
    for k in v[0]:
        if len({r[k] for r in v})>1: diff[k]+=1
print(diff)
# per vehicle time gaps
veh=collections.defaultdict(list)
for r in rows:
    if r["ERZET"]!="000000":
        veh[r["ZLRNO"]].append(dt.datetime.strptime(r["ERDAT"]+r["ERZET"],"%Y%m%d%H%M%S"))
gaps=[]
for k,ts in veh.items():
    ts=sorted(set(ts))
    for a,b in zip(ts,ts[1:]):
        gaps.append((b-a).total_seconds()/3600)
import statistics
for th in (1,2,3,4,6,8,12):
    print(th, sum(x>th for x in gaps))
