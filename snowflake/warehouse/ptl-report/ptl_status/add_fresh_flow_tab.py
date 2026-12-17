"""PTL picking dashboard (user 01-12-2026, PTL FRESH process note): new tab 'PTL FRESH process flow' = stock in each
process storage type (V05 > V06 > V09 > V10 > V12 > V18 > V25 > V07) = qty still to be processed, in process sequence.
View rows ROW_SRC 'FLOW' (BRONZE.LQUA, setup_ptl_status.py); existing 4 tabs get page filter row_src = STATUS.
Re-runnable. Run after the other ptl_status Pulse scripts. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID, DS = "f38db886-971a-48ad-8b92-a70f37aee8ad", "wm_ptl_wave_status"

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
json.dump(ds, open(os.path.join(HERE, "backup_ds_ptl_flow.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
ND = [{"col": "ROW_SRC", "key": "row_src", "type": "text", "group": "Source", "label": "Row source"},
      {"col": "FLOW_STEP", "key": "flow_step", "type": "text", "group": "Process", "label": "Process step (storage type)"},
      {"col": "FLOW_NEXT", "key": "flow_next", "type": "text", "group": "Process", "label": "Next action"}]
NM = [{"key": "flow_qty", "label": "Qty to process", "agg": "sum", "col": "FLOW_QTY", "format": "num", "time_agg": "sum"},
      {"key": "flow_bins", "label": "Bins / HU", "agg": "count_distinct", "col": "FLOW_BIN_KEY", "format": "num", "time_agg": "sum"}]
ds["dimensions"] = [d for d in ds["dimensions"] if d["key"] not in {x["key"] for x in ND}] + ND
ds["measures"] = [m for m in ds["measures"] if m["key"] not in {x["key"] for x in NM}] + NM
print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, "backup_dash_f38db886_flow.json"), "w"), indent=1)
pages = [p for p in rep["definition"]["pages"] if p["id"] != "p5"]
for p in pages:
    p["filters"] = [f for f in (p.get("filters") or []) if f["dim"] != "row_src"] + [{"dim": "row_src", "op": "in", "values": ["STATUS"]}]
T = lambda id, title, dims, meas, x, y, w, h, limit, sort: {"id": id, "type": "table", "title": title, "dims": dims,
    "measures": meas, "x": x, "y": y, "w": w, "h": h, "limit": limit, "sort": {"by": sort[0], "dir": sort[1]}}
vis = [{"id": "fk0", "type": "kpi", "title": "Qty to process (all steps)", "dims": [], "measures": ["flow_qty"], "x": 0, "y": 0, "w": 5, "h": 3},
       {"id": "fk1", "type": "kpi", "title": "Bins / HU holding stock", "dims": [], "measures": ["flow_bins"], "x": 5, "y": 0, "w": 5, "h": 3},
       {"id": "lastref_p5", "type": "table", "title": "Last refreshed", "dims": [], "measures": ["refreshed_at"], "totals": False, "x": 10, "y": 0, "w": 2, "h": 3},
       T("fseq", "Process sequence - storage type wise qty to process (MSA > V05 > V06 > V09 > V10 > V12 > V18 > V25 > V07)",
         ["flow_step", "flow_next"], ["flow_qty", "flow_bins"], 0, 1, 12, 6, 20, ("flow_step", "asc")),
       T("fdc", "RDC x process step", ["flow_step", "dc"], ["flow_qty", "flow_bins"], 0, 2, 12, 9, 50, ("flow_step", "asc")),
       T("fbin", "Bin / HU wise stock in process", ["dc", "flow_step", "bin"], ["flow_qty"], 0, 3, 12, 12, 5000, ("flow_qty", "desc"))]
pages.append({"id": "p5", "name": "PTL FRESH process flow", "filters": [{"dim": "row_src", "op": "in", "values": ["FLOW"]}],
              "slicers": [{"dim": "dc"}, {"dim": "flow_step"}], "visuals": vis})
rep["definition"]["pages"] = pages
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))

for v in vis:
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": v["dims"], "measures": v["measures"],
                     "filters": pages[-1]["filters"], "limit": min(v.get("limit", 10), 12), "sort": v.get("sort")})
    print(v["id"], r.status_code, r.json()["data"]["rows"][:12] if r.ok else r.text[:300])
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["dc"], "measures": ["bgt", "pend", "bins_pend"], "filters": pages[0]["filters"]})
print("status tabs", r.json()["data"]["rows"])
