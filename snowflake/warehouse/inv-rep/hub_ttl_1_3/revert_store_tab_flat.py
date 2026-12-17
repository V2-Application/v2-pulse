"""03-12-2026: user wants ONLY a pop-up (not possible until Pulse supports it) - remove the drop-down:
sinv back to the flat table (from backup_dash_05fa_pre_tree.json, with HU Count / HU Aging cols), no 'shu'. Login env PE/PP."""
import os, sys, json, getpass
if not os.environ.get("PE"): os.environ["PE"] = input("Pulse emp code: ").strip()
if not os.environ.get("PP"): os.environ["PP"] = getpass.getpass("V2 Parivar password (hidden): ")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
os.chdir(os.path.dirname(os.path.abspath(__file__)))
DASH = "05fa15fe-8cd7-4ee0-a1b8-50304c088719"
old = json.load(open("backup_dash_05fa_pre_tree.json"))
flat = next(v for p in old["definition"]["pages"] if p["id"] == "p_store" for v in p["visuals"] if v["id"] == "sinv")
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_revert_flat.json", "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
page = next(p for p in d["pages"] if p["id"] == "p_store")
page["visuals"] = [flat]
body["definition"] = d
print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))
chk = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]["definition"]
pv = next(p for p in chk["pages"] if p["id"] == "p_store")["visuals"]
print("p_store visuals:", [(v["id"], "tree" in v, v["dims"], v["measures"][-2:]) for v in pv])
q = {"dataset": "inv_loc_fmt_rows", "dims": flat["dims"], "measures": flat["measures"],
     "filters": pv[0] and page["filters"] + [{"dim": "st_label", "op": "in", "values": ["HA10 - ITNGR"]}], "limit": 50}
x = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
rows = x.json().get("data", {}).get("rows", []) if x.ok else []
print("HA10 query", x.status_code, len(rows), "rows; 0005 line:", [r for r in rows if r[0] == "1040"][:1])
