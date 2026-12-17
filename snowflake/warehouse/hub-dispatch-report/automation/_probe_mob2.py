import sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect
from build_hub_dispatch import pull
zh = pull("ZHU_DETAILS", ["VEHICLE_NUMBER", "DRIVER_NAME", "DRIVER_MOB"], "")
print("ZHU_DETAILS rows", len(zh))
m = {r["VEHICLE_NUMBER"].replace(" ", "").upper(): r for r in zh}
c = connect().cursor()
v = c.execute("""SELECT VEHICLE_NO, ANY_VALUE(DRIVER), COUNT(DISTINCT HU) FROM V2RETAIL.GOLD.HUB_DISPATCH_HU
  WHERE GATE_EXIT_DATE >= '2026-10-01' GROUP BY 1""").fetchall()
hit = [(x, m.get((x[0] or "").replace(" ", "").upper()[:10])) for x in v]
print("vehicles", len(v), "in master", sum(1 for _, y in hit if y), "with mob", sum(1 for _, y in hit if y and y["DRIVER_MOB"]))
print("HUs", sum(x[2] for x in v), "HUs covered", sum(x[2] for x, y in hit if y and y["DRIVER_MOB"]))
for x, y in hit[:15]:
    if y: print(x[0], x[1], "|", y["DRIVER_NAME"], y["DRIVER_MOB"])
