"""PTL picking dashboard (user 01-12-2026: "show me only bin which is not started").
Bin wise tab (p3, ?page=2): fixed page filter status = NOT STARTED, status slicer removed, table retitled,
DONE tiles (Qty DONE / DONE % / bins DONE would always be 0) removed, remaining tiles re-flowed.
Run after register_ptl_status_pulse.py + add_bin_counts.py. Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = "f38db886-971a-48ad-8b92-a70f37aee8ad"
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, "backup_dash_f38db886_notstarted.json"), "w"), indent=1)
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p3")
p["filters"] = [{"dim": "status", "op": "in", "values": ["PENDING"]}]
p["slicers"] = [s for s in p["slicers"] if s["dim"] != "status"]
p["visuals"] = [v for v in p["visuals"] if v["id"] not in ("ck1", "ck3", "ckbd")]
row0 = ["ck0", "ck2", "ck4", "ckbp", "lastref_p3"]       # Qty BGT | Qty PENDING | Qty SHORT | bins PENDING | last refreshed
x = 0
for vid, w in zip(row0, (2, 3, 2, 3, 2)):
    v = next(v for v in p["visuals"] if v["id"] == vid)
    v.update(x=x, y=0, w=w)
    x += w
order = row0 + [v["id"] for v in p["visuals"] if v["id"] not in row0]
p["visuals"] = sorted(p["visuals"], key=lambda v: order.index(v["id"]))
cb = next(v for v in p["visuals"] if v["id"] == "cbin")
cb.update(y=1, title="Bin wise - PENDING bins only (full list: master Export)")
p["name"] = "Bin wise (pending)"
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
f = p["filters"] + [{"dim": "ptl_type", "op": "in", "values": ["PTL-BIN TO BIN"]}]
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": rep["dataset"], "dims": ["dc"], "measures": ["bins_pend", "pend"], "filters": f})
print(r.json()["data"]["rows"])
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": rep["dataset"], "dims": ["ptl_type", "dc"], "measures": ["bins_pend", "pend"], "filters": p["filters"]})
print(r.json()["data"]["rows"])
