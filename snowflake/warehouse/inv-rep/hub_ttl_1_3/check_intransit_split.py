"""03-12-2026: INTRANSIT route split lines (x101-x105) on Store Inventory tab - resave dataset (BI cache) and query HA10 / all stores."""
import os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
DASH, DS = "05fa15fe-8cd7-4ee0-a1b8-50304c088719", "inv_loc_fmt_rows"
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS][0]
print("dataset resave", pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))
d = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]["definition"]
page = next(p for p in d["pages"] if p["id"] == "p_store")
v = page["visuals"][0]
for lab, extra in (("HA10", [{"dim": "st_label", "op": "in", "values": ["HA10 - ITNGR"]}]), ("ALL", [])):
    f = page["filters"] + extra + [{"dim": "date", "op": "in", "values": ["2026-12-02"]}]
    x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": v["dims"], "measures": v["measures"], "filters": f, "limit": 100})
    rows = x.json().get("data", {}).get("rows", []) if x.ok else []
    print(lab, x.status_code, len(rows), "rows")
    if not x.ok: print(x.text[:600])
    for r in rows:
        if r[0][1:3] == "10" and r[0][1] == "1" or r[0] in ("1100", "2100") or r[0][:3] in ("110", "210"):
            print("   ", r[0], r[1], r[5], "| op_q", r[6], "cl_q", r[8] if len(r) > 8 else None)
