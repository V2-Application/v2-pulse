import sys, time
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect
from build_hub_dispatch import pull_in
c = connect().cursor()
rows = c.execute("SELECT HU, HUB_TO_ST_DELIVERY, VEHICLE_NO FROM V2RETAIL.GOLD.HUB_DISPATCH_HU WHERE GATE_EXIT_DATE='2026-10-15'").fetchall()
dl = {r[1] for r in rows if r[1]}
t = time.time()
pg = pull_in("ZWM_HU_PGI", ["EXIDV", "VBELN", "ZLRNO", "ZMOB"], "VBELN", dl)
print("deliveries", len(dl), "pgi rows", len(pg), f"{time.time()-t:.1f}s")
m = {(r["EXIDV"], r["VBELN"]): r for r in pg}
hit = [m.get((h, d)) for h, d, v in rows]
print("HUs", len(rows), "matched", sum(1 for x in hit if x), "with mob", sum(1 for x in hit if x and x["ZMOB"]),
      "vehicle same", sum(1 for (h, d, v), x in zip(rows, hit) if x and x["ZLRNO"].replace(" ", "") == (v or "").replace(" ", "")))
import collections
c2 = connect().cursor()
g = {r[0]: r for r in c2.execute("SELECT HU, VEHICLE_NO, LR_NO, DRIVER, GATE_EXIT_NO FROM V2RETAIL.GOLD.HUB_DISPATCH_HU WHERE GATE_EXIT_DATE='2026-10-15'").fetchall()}
pairs = collections.Counter()
for (h, d, v), x in zip(rows, hit):
    if x: pairs[(g[h][1], g[h][2], g[h][3], x["ZLRNO"], x["ZMOB"])] += 1
for k, n in pairs.most_common(12): print(n, k)
