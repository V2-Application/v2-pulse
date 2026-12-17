"""Update wm_do_pend dataset description (hourly), keep the mart copy off, check what the dashboard reads. Login env PE/PP."""
import sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == "wm_do_pend"][0]
json.dump(ds, open("backup_ds_wm_do_pend_pre_hourly.json", "w"), indent=1, default=str)
ds["description"] = ("DH24 / DW01 DOs pending: PICKING NOT STARTED (no picker scan yet) + PARTIALLY PICKED - DO OPEN (some scans, "
                     "short qty not yet moved to V11). Pending qty = DO qty not picked. Ageing from DO date. LIVE HOURLY: nightly SAP "
                     "closing + hourly SAP top-up 07:30-22:30 IST (new DOs, HHT scans, PGI / V11 closes) - see Last refreshed.")
print("dataset", pulse.call("PUT", "/api/v1/admin/bi/datasets/wm_do_pend", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}).get("detail"))
m = pulse.s.get(pulse.B + "/api/v1/admin/bi/mart").json()
txt = json.dumps(m, default=str); i = txt.find('"code": "wm_do_pend"')
print("mart", txt[i:i + 250])
q = {"dataset": "wm_do_pend", "dims": ["dc"], "measures": ["pend_dos", "notstart_dos", "partial_dos", "pend_qty", "refreshed_at"],
     "filters": [{"dim": "row_pend", "op": "in", "values": ["PENDING"]}], "limit": 10}
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
print(r.status_code, json.dumps(r.json(), default=str)[:900])
