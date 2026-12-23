# SUPERSEDED 19-11-2026 by add_sale_tab.py (user: remove sale from tabs 1-3, one separate Sale tab). Do NOT re-run.
"""C-ARTICLE REPORT: sale date slicer on all tabs (user 19-11-2026)."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_saleslicer.json"), "w"), indent=1)
for p in rep["definition"]["pages"]:
    sl = p.setdefault("slicers", [])
    for d in ("sale_day",):
        if d not in [s["dim"] for s in sl]:
            sl.insert(0, {"dim": d})
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
v = pulse.s.get(pulse.B + "/api/v1/bi/datasets/co_c_article/values", params={"dim": "sale_day"})
print(v.status_code, v.text[:400])
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": ["plant"], "measures": ["sold_arts", "sale_qty", "sale_value"],
                 "filters": [{"dim": "sale_day", "op": "in", "values": ["2026-11-18 (Wed)"]}], "limit": 3, "sort": {"by": "sale_qty", "dir": "desc"}})
print(r.status_code, r.text[:500])
