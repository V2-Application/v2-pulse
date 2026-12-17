"""Remove visuals by title from a Pulse dashboard and close the empty row. Usage: remove_visuals.py <dash json file> "Title 1" "Title 2" ..."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = sys.argv[1] if len(sys.argv[1]) == 36 else json.load(open(os.path.join(HERE, sys.argv[1])))["id"]   # dashboard id or json file
DROP = {t.strip().lower() for t in sys.argv[2:]}
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_rm.json"), "w"), indent=1)
for p in rep["definition"]["pages"]:
    gone = [v for v in p["visuals"] if (v.get("title") or "").strip().lower() in DROP]
    if not gone:
        continue
    y = min(v["y"] for v in gone); h = max(v["y"] + v["h"] for v in gone) - y
    p["visuals"] = [v for v in p["visuals"] if v not in gone]
    if not any(v["y"] < y + h and v["y"] + v["h"] > y for v in p["visuals"]):
        for v in p["visuals"]:
            if v["y"] >= y + h:
                v["y"] -= h
    print(p["name"], "removed", [v["title"] for v in gone])
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
for p in pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]["definition"]["pages"]:
    print(p["name"], [(v["title"], v["y"]) for v in p["visuals"]])
