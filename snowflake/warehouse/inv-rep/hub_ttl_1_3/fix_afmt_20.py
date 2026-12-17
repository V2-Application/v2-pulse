"""26-11: tab 1 table afmt had 22 measures (Pulse max 20 -> 422, table blank). Drop the two always-empty ones: veh, crf_q. Login via env PE/PP."""
import sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
D = "05fa15fe-8cd7-4ee0-a1b8-50304c088719"
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{D}").json()["data"]
open("backup_dash_05fa_pre_afmt20.json", "w").write(json.dumps(rep, indent=1))
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
for p in d["pages"]:
    for v in p["visuals"]:
        if len(v["measures"]) > 20:
            v["measures"] = [m for m in v["measures"] if m not in ("veh", "crf_q")][:20]
            print(p["id"], v["id"], len(v["measures"]))
body["definition"] = d
pulse.call("PUT", f"/api/v1/bi/reports/{D}", body)
for p in d["pages"]:
    for v in p["visuals"]:
        q = {"dataset": rep["dataset"], "dims": v.get("dims", []), "measures": v["measures"], "filters": p.get("filters", []), "limit": 50}
        x = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
        print(p["id"], v["id"], x.status_code)
