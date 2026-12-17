"""C-ARTICLE REPORT (user 23-11-2026): 0017 aging table on Sale(MRDC) = MRDC level, ONE all-India total line (not store wise).
t17age: no dims, totals off, h=3; visuals below move up 4 (table was h=6 from age17_table_only.py). Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_age17mrdc.json"), "w"), indent=1)
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p4")
t = next(v for v in p["visuals"] if v["id"] == "t17age")
if t["h"] == 6:
    for v in p["visuals"]:
        if v["y"] >= 10:
            v["y"] -= 4
t.update(title="MRDC 0017 aging - TTL (stock should not stay in 0017)", dims=[], totals=False, h=3)
t.pop("sort", None)
t["limit"] = 1
print(sorted((v["y"], v["x"], v["h"], v["id"]) for v in p["visuals"]))
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
d = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": [], "measures": t["measures"], "limit": 1}, timeout=300).json()["data"]
print([c["label"] for c in d["columns"]], d["rows"])
