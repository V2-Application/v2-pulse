"""Inventory Summary dashboard 05fa15fe, tab CO-TTL as MIS: titles for the new line 1.3 TTL-HUB (26-11-2026).
Login via env PE / PP (never stored)."""
import sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
DASH = "05fa15fe-8cd7-4ee0-a1b8-50304c088719"
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
open(r"C:\Users\anupam.singh\Desktop\INV-REP\hub_ttl_1_3\backup_dash_05fa_pre_hub13.json", "w").write(json.dumps(rep, indent=1))
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
for p in d["pages"]:
    if p["id"] != "p_rec":
        continue
    for v in p["visuals"]:
        if v["id"] == "rk1":
            v["title"] = "CO-TTL - company stock: 1.1 TTL-STORE + 1.2 TTL-DC + 1.3 TTL-HUB (store ST_HUB_PRD not added) (Rs Cr)"
        elif v["id"] == "rk2":
            v["title"] = "Not in MIS CO-TTL - other hub SLocs, other locations, PRD, MKT, store ST_HUB_PRD memo (Rs Cr)"
        elif v["id"] == "rtab":
            t = v["title"]
            add = ("1.3 TTL-HUB = hub SLoc 0001 stock: 1 FRESH (fresh HUs at hub, PRD HU type F) and 2 GRT (rest), each split 1 DB03 / 2 OTHERS HUB. "
                   "Store ST_HUB_PRD is the same fresh stock, so it is shown under 2.7 and not added to CO-TTL. ")
            if "1.3 TTL-HUB" not in t:
                v["title"] = t.replace("BGT-Q/BGT-V", add + "BGT-Q/BGT-V", 1)
body["definition"] = d
print(pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body).get("data", {}).get("updated_at"))
