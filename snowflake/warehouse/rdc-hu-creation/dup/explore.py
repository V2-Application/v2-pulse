import sys, json, time, datetime as dt, collections
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
from build_bulk_bin_report import sap_call
F = ["VENUM","EXIDV","EXIDV2","ERDAT","AEDAT","AEZET","ERNAM","VHILM","VPOBJ","VPOBJKEY","VSTEL","WERKS","STATUS","UEVEL"]
rows = []
t0=time.time()
for n in range(int(sys.argv[1]), -1, -1):
    d = (dt.date.today()-dt.timedelta(days=n)).strftime("%Y%m%d")
    r = sap_call("sap_read_table", {"env":"prod","table":"VEKP","fields":F,"where":f"ERDAT = '{d}'","limit":500000})
    g = r.get("rows",[]); rows += g
    print(d, len(g), r.get("row_count"), f"{time.time()-t0:.0f}s", flush=True)
json.dump(rows, open("vekp_sample.json","w"))
