"""Excess stock MAJ CAT dashboard: Season wise summary table on the Store wise tab, under the tiles (user 19-11-2026)."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_excess_majcat_dash.json")))["id"]
H = 5
VIS = {"id": "aseason", "type": "table", "title": "Season wise summary", "dims": ["season"],
       "measures": ["stores", "lines", "stk", "pipe", "stk_pipe", "mbq", "keep", "ex_tot", "ex", "ex_pipe", "ex_val", "ex_ns", "dead",
                    "dead_val", "out", "left"], "x": 0, "w": 12, "h": H, "limit": 50, "sort": {"by": "ex", "dir": "desc"}}
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_season.json"), "w"), indent=1)
p = rep["definition"]["pages"][0]
if not any(v["id"] == VIS["id"] for v in p["visuals"]):
    top = max(v["y"] + v["h"] for v in p["visuals"] if v["type"] == "kpi" or v["id"].startswith("lastref"))
    VIS["y"] = top
    for v in p["visuals"]:
        if v["y"] >= top:
            v["y"] += H
    p["visuals"].insert(next(i for i, v in enumerate(p["visuals"]) if v["type"] != "kpi"), VIS)
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": rep["dataset"], "dims": ["season"], "measures": VIS["measures"], "limit": 50, "sort": VIS["sort"]})
print(r.status_code)
d = r.json()["data"]; keys = [c["key"] for c in d["columns"]]
for row in d["rows"]:
    x = dict(zip(keys, row)); print(x["season"], x["stores"], x["lines"], round(x["stk"]), round(x["ex"]), round(x["ex_val"] / 1e7, 2), round(x["dead"]), round(x["left"]))
