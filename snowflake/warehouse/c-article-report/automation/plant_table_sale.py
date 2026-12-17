"""C-ARTICLE REPORT (user 23-11-2026): Plant wise tab, table 'Plant wise C-articles' (s4):
add TD / last 7 days / MTD sale qty + value, remove stock location columns 0002 / 0003 / 0004.
TTL stock (stock_qty / stock_value) is unchanged. Patches the LIVE definition, re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
VID = sys.argv[1] if len(sys.argv) > 1 else "s4"
DROP = {"stk_0002", "stk_0003", "stk_0004"}
SALE = ["td_qty", "td_value", "l7_qty", "l7_value", "mtd_qty", "mtd_value"]

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_{VID}_stk.json"), "w"), indent=1)
v = next(v for v in next(p for p in rep["definition"]["pages"] if p["id"] == "p1")["visuals"] if v["id"] == VID)
ms = [m for m in v["measures"] if m not in DROP and (VID != "s4" or m not in SALE)]
if VID == "s4":   # s4 also gets the TD / L7D / MTD sale columns
    i = ms.index("stock_value") + 1
    ms = ms[:i] + SALE + ms[i:]
v["measures"] = ms
print(v["measures"], len(v["measures"]))
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
q = {"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"], "limit": 3, "sort": v.get("sort")}
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
print(r.status_code, json.dumps([c["label"] for c in r.json()["data"]["columns"]]) if r.ok else r.text[:300])
print(json.dumps(r.json()["data"]["rows"], default=str)[:800] if r.ok else "")
t = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": [], "measures": SALE, "limit": 1})
print("totals", t.json()["data"]["rows"] if t.ok else t.text[:300])

