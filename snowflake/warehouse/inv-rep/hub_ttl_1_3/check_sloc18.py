import sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
DS = "inv_loc_fmt_rows"
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS][0]
print("dataset resave", pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))
x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["layout", "row_no", "sloc_desc"], "measures": ["op_q", "cl_q", "cl_v"],
    "filters": [{"dim": "row_no", "op": "in", "values": ["1090", "1095", "1100"]}, {"dim": "date", "op": "in", "values": ["2026-12-02"]}], "limit": 50})
print(x.status_code)
for r in (x.json()["data"]["rows"] if x.ok else []): print("  ", r)
if not x.ok: print(x.text[:500])
