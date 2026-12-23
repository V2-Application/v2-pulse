"""PTL picking dashboard (user 01-12-2026): process-flow tab per PTL type - p5 PTL FRESH, p6 PTL GRT, p7 PTL BIN TO BIN.
Same layout as p5 (add_fresh_flow_tab.py), page filter row_src = FLOW + flow_type (view column FLOW_TYPE,
setup_ptl_status.py). Re-runnable. Needs env PE / PP."""
import copy, json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID, DS = "f38db886-971a-48ad-8b92-a70f37aee8ad", "wm_ptl_wave_status"

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
json.dump(ds, open(os.path.join(HERE, "backup_ds_ptl_flowtype.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
ND = {"col": "FLOW_TYPE", "key": "flow_type", "type": "text", "group": "Process", "label": "Process (PTL type)"}
ds["dimensions"] = [d for d in ds["dimensions"] if d["key"] != "flow_type"] + [ND]
print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, "backup_dash_f38db886_flowtype.json"), "w"), indent=1)
pages = [p for p in rep["definition"]["pages"] if p["id"] not in ("p6", "p7")]
p5 = next(p for p in pages if p["id"] == "p5")
TABS = [("p5", "", "PTL-FRESH", "PTL FRESH process flow"),
        ("p6", "g", "PTL-GRT", "PTL GRT process flow"),
        ("p7", "b", "PTL-BIN TO BIN", "PTL BIN TO BIN process flow")]
base_vis = [dict(v, id=v["id"]) for v in p5["visuals"]]
for pid, sfx, ftype, name in TABS:
    filt = [{"dim": "row_src", "op": "in", "values": ["FLOW"]}, {"dim": "flow_type", "op": "in", "values": [ftype]}]
    if pid == "p5":
        p5.update(name=name, filters=filt)
        continue
    vis = copy.deepcopy(base_vis)
    for v in vis:
        v["id"] = v["id"].replace("_p5", "") + sfx + ("_" + pid if v["id"].endswith("_p5") else "")
        if v["id"].startswith("fseq"):
            v["title"] = v["title"].replace("Process sequence", f"{ftype} process sequence")
    pages.append({"id": pid, "name": name, "filters": filt, "slicers": copy.deepcopy(p5.get("slicers", [])), "visuals": vis})
rep["definition"]["pages"] = pages
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))

ids = [v["id"] for p in pages for v in p["visuals"]]
assert len(ids) == len(set(ids)), "duplicate visual ids"
for p in pages[-3:] if len(pages) >= 7 else pages:
    if not p["id"] in ("p5", "p6", "p7"):
        continue
    print("==", p["id"], p["name"], [v["id"] for v in p["visuals"]])
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["flow_step"], "measures": ["flow_qty", "flow_bins"],
                     "filters": p["filters"], "limit": 20, "sort": {"by": "flow_step", "dir": "asc"}})
    for row in r.json()["data"]["rows"]:
        print("  ", row)
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["dc"], "measures": ["pend"], "filters": pages[0]["filters"]})
print("status tabs", r.json()["data"]["rows"])
