"""03-12-2026: Store Inventory (p_store / sinv) - move NEG OP/CL qty + value columns to the end. Backup next to script."""
import os, sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
os.chdir(os.path.dirname(os.path.abspath(__file__)))
DASH, DS = "05fa15fe-8cd7-4ee0-a1b8-50304c088719", "inv_loc_fmt_rows"
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_neg_last.json", "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
page = next(p for p in d["pages"] if p["id"] == "p_store")
v = next(x for x in page["visuals"] if x["id"] == "sinv")
print("before:", v["measures"])
neg = [m for m in v["measures"] if m.startswith("neg_")]
v["measures"] = [m for m in v["measures"] if m not in neg] + neg
print("after: ", v["measures"])
body["definition"] = d
print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))
x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": v["dims"], "measures": v["measures"],
    "filters": page["filters"] + [{"dim": "row_no", "op": "in", "values": ["0022"]}], "limit": 5})
j = x.json()["data"]
print(x.status_code, [c if isinstance(c, str) else c.get("key") for c in j.get("columns", [])][-6:])
