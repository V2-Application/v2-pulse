"""03-12-2026: pop-up columns: Store Name | Source | UP / DOWN | Maj Cat | HU Created | HU No | HU QTY | HU VALUE | HU Aging
(Segment / Division / Sub Division removed). UP/DOWN = CO-Intransit G.FATHER (INTRANSIT-UP / -DN), INT HUs only."""
import os, sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
os.chdir(os.path.dirname(os.path.abspath(__file__)))
DASH, DS = "05fa15fe-8cd7-4ee0-a1b8-50304c088719", "inv_loc_fmt_rows"
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS][0]
ds["dimensions"] = [x for x in ds["dimensions"] if x["key"] != "up_down"] + [{"col": "UP_DOWN", "key": "up_down", "type": "text", "group": "HU", "label": "UP / DOWN"}]
print("dataset", pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_drill_updn.json", "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
page = next(p for p in d["pages"] if p["id"] == "p_store")
dr = next(x for x in page["visuals"] if x["id"] == "sinv")["drill"]
dr["dims"] = ["st_name", "src_name", "up_down", "major_category", "hu_date", "hu_no"]
body["definition"] = d
print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))
for st, rn in (("HA10 - ITNGR", "1102"), ("HA10 - ITNGR", "1105"), ("HU65 - PRAYAGRAJ-1(KATRA)", "1100"), ("HA10 - ITNGR", "1040")):
    x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": dr["dims"], "measures": dr["measures"],
        "filters": page["filters"] + [{"dim": "st_label", "op": "in", "values": [st]}, {"dim": "date", "op": "in", "values": ["2026-12-02"]}, {"dim": "row_no", "op": "in", "values": [rn]}], "limit": 5000})
    j = x.json()["data"]; rows = [z for z in j["rows"] if z[5] is not None]
    if rn == "1102": print("columns:", [c["label"] if isinstance(c, dict) else c for c in j["columns"]])
    print(st[:4], rn, x.status_code, len({z[5] for z in rows}), "HUs | up/down:", {k: len({z[5] for z in rows if z[2] == k}) for k in {z[2] for z in rows}}, "|", rows[0] if rows else None)
