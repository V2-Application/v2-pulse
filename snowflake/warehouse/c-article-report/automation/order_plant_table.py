"""C-ARTICLE REPORT (user 23-11-2026): Plant wise C-articles (p1/s4) column order:
STR -> sale qty -> sale value -> stock qty -> stock value -> others. Unknown measures go to the end. Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
ORDER = ["str_plt_td", "str_plt_l7", "str_plt_l30",
         "td_qty", "l7_qty", "mtd_qty",
         "td_value", "l7_value", "mtd_value",
         "stk_0001", "stk_0006", "stk_0017", "stock_qty",
         "stk_0001_v", "stk_0006_v", "stk_0017_v", "stock_value",
         "in_stock", "versions"]

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_s4order.json"), "w"), indent=1)
v = next(v for p in rep["definition"]["pages"] if p["id"] == "p1" for v in p["visuals"] if v["id"] == "s4")
old = v["measures"]
v["measures"] = [m for m in ORDER if m in old] + [m for m in old if m not in ORDER]
assert sorted(old) == sorted(v["measures"])
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
d = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"],
                                                     "limit": 2, "sort": v.get("sort")}, timeout=180).json()["data"]
print([c["label"] for c in d["columns"]])
for r in d["rows"]:
    print("  ", r)
