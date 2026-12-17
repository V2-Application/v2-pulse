"""02-12: FRK-PRD blank L2 line (ROW_NO 0051P) added in V_BI_INV_LOC_FMT_ROWS12. Re-save dataset to clear Pulse cache, check query."""
import sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == "inv_loc_fmt_rows"][0]
print("dataset", pulse.call("PUT", "/api/v1/admin/bi/datasets/inv_loc_fmt_rows",
      {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}).get("detail"))
try:
    print("mart", pulse.call("PUT", "/api/v1/admin/bi/mart/datasets/inv_loc_fmt_rows", {"serve": False}))
except Exception as e:
    print("mart skip", e)
q = {"dataset": "inv_loc_fmt_rows", "dims": ["row_no", "st_cd", "status", "st_stat", "loc", "sloc_desc"], "measures": ["cl_q", "cl_v"],
     "filters": [{"dim": "layout", "op": "in", "values": ["FMT"]}, {"dim": "row_no", "op": "in", "values": ["0050", "0051", "0051P", "0052"]}],
     "sort": {"by": "row_no", "dir": "asc"}, "limit": 20}
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
print(r.status_code, json.dumps(r.json(), default=str)[:1500])
