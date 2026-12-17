"""C-ARTICLE REPORT (user 23-11-2026): remove table 'SEA wise TTL Qty & Value' (visual sseason, Plant wise tab p1).
Visuals below it move up when nothing else sits beside it. Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
VID = sys.argv[1] if len(sys.argv) > 1 else "sseason"   # 23-11 also s5 Discount x campaign, a1 Product hierarchy (p3)
PID = sys.argv[2] if len(sys.argv) > 2 else "p1"
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_rm_{VID}.json"), "w"), indent=1)
p = next(p for p in rep["definition"]["pages"] if p["id"] == PID)
for v in p["visuals"]:
    print(v["id"], v.get("layout") or {k: v.get(k) for k in ("x", "y", "w", "h")})
v = next((v for v in p["visuals"] if v["id"] == VID), None)
if v:
    lay = lambda o: o.get("layout") or o
    L = lay(v)
    y0, h = L["y"], L["h"]
    p["visuals"] = [o for o in p["visuals"] if o["id"] != VID]
    beside = [o for o in p["visuals"] if lay(o)["y"] < y0 + h and lay(o)["y"] + lay(o)["h"] > y0]
    if not beside:
        for o in p["visuals"]:
            if lay(o)["y"] >= y0 + h:
                lay(o)["y"] -= h
    print("removed", VID, "beside:", [o["id"] for o in beside])
    for o in p["visuals"]:
        print("  ", o["id"], lay(o))
    body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
    print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
print(PID, "now:", [(x["id"], x.get("title")) for p in rep["definition"]["pages"] if p["id"] == PID for x in p["visuals"]])
