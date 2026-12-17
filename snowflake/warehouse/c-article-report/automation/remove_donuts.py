"""C-ARTICLE REPORT dashboard: remove Status / Campaign type / Stock status donuts (user 19-11-2026), move rows up."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
DROP = {"status", "campaign type", "stock status"}
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_donuts.json"), "w"), indent=1)
for p in rep["definition"]["pages"]:
    gone = [v for v in p["visuals"] if (v.get("title") or "").strip().lower() in DROP]
    if not gone:
        continue
    y, h = min(v["y"] for v in gone), max(v["y"] + v["h"] for v in gone) - min(v["y"] for v in gone)
    p["visuals"] = [v for v in p["visuals"] if v not in gone]
    if not any(v["y"] < y + h and v["y"] + v["h"] > y for v in p["visuals"]):   # row now empty: close the gap
        for v in p["visuals"]:
            if v["y"] >= y + h:
                v["y"] -= h
    print(p["name"], "removed", [v["title"] for v in gone])
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
for p in pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]["definition"]["pages"]:
    print(p["name"], [(v["title"], v["y"]) for v in p["visuals"]])
