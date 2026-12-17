import sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
DS = "inv_loc_fmt_rows"
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS][0]
print("dataset resave", pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))
x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["row_no", "sloc_desc"], "measures": ["cl_q"],
    "filters": [{"dim": "layout", "op": "in", "values": ["STORE"]}, {"dim": "row_no", "op": "in", "values": ["0021", "0022", "0023", "0024", "1100"]}], "limit": 50})
print(x.status_code, x.json()["data"]["rows"] if x.ok else x.text[:500])
