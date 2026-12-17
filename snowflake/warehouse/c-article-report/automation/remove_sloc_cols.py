"""C-ARTICLE REPORT (user 23-11-2026): remove SLOC 0003 and 0004 stock columns from every visual on all tabs
(stk_0003/stk_0004 on C-list tabs, mr_0003_*/mr_0004_* on the MRST tabs). TTL stock measures are unchanged.
Patches the LIVE definition, re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
DROP = {"stk_0002", "stk_0003", "stk_0004", "mr_0002_q", "mr_0002_v", "mr_0003_q", "mr_0003_v", "mr_0004_q", "mr_0004_v"}   # 0002 added 23-11

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_sloc34.json"), "w"), indent=1)
for p in rep["definition"]["pages"]:
    for v in p["visuals"]:
        gone = [m for m in v["measures"] if m in DROP]
        if gone:
            v["measures"] = [m for m in v["measures"] if m not in DROP]
            print(p["id"], p["name"], v["id"], v.get("title"), "removed", gone)
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
chk = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
left = [(p["id"], v["id"]) for p in chk["definition"]["pages"] for v in p["visuals"] if set(v["measures"]) & DROP]
print("left", left)
bad = 0
for p in chk["definition"]["pages"]:
    for v in p["visuals"]:
        q = {"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"], "filters": p.get("filters", []), "limit": 1}
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
        bad += r.status_code != 200
        if not r.ok:
            print("FAIL", p["id"], v["id"], r.text[:200])
print("BAD", bad)

