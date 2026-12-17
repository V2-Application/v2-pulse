"""C-ARTICLE REPORT (user 23-11-2026): SEA wise sale (Sale tab, tssn) + TD GM % only (table at the 20-measure cap).
Measure mr_td_gmp = growth(MR_TD_SG, MR_TD_V) = GM / sale value on the MRST rows (Snowflake MRST C-article report),
label renamed to 'TD-GM%' (also shows on the MRST tabs). Placed right after TD-Sale-V. Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
M = "mr_td_gmp"
VID = sys.argv[1] if len(sys.argv) > 1 else "tssn"   # tssn = SEA wise, tdiv = DIV wise (23-11)

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
for k in ("reports", "updated_at"):
    ds.pop(k, None)
m = next(m for m in ds["measures"] if m["key"] == M)
print("measure", m)
m["label"] = "TD-GM%"
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_tdgm_{VID}.json"), "w"), indent=1)
v = next(v for p in rep["definition"]["pages"] if p["id"] == "p4" for v in p["visuals"] if v["id"] == VID)
ms = [x for x in v["measures"] if x != M]
i = ms.index("td_value") + 1
v["measures"] = ms[:i] + [M] + ms[i:]
assert len(v["measures"]) <= 20, len(v["measures"])
print(v["measures"], len(v["measures"]))
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"],
                                                     "limit": 10, "sort": v.get("sort")}, timeout=120)
d = r.json()["data"]
j = v["measures"].index(M) + 1
print(r.status_code, [c["label"] for c in d["columns"]][j - 2:j + 2])
for row in d["rows"]:
    print("  ", row[:len(v["dims"])], row[j - 1 + len(v["dims"]) - 1:j + len(v["dims"])])
t = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": [], "measures": [M], "limit": 1}).json()["data"]
print("total", t["rows"])
