"""03-12-2026: user asked to remove tab ?page=2 on Inventory Summary 05fa15fe. Backup next to script."""
import os, sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
os.chdir(os.path.dirname(os.path.abspath(__file__)))
DASH = "05fa15fe-8cd7-4ee0-a1b8-50304c088719"
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
d = rep["definition"]
print("before:", [(i, p["id"], p["name"], [v["id"] for v in p["visuals"]]) for i, p in enumerate(d["pages"])])
if len(sys.argv) > 1 and sys.argv[1] == "go":
    json.dump(rep, open("backup_dash_05fa_pre_remove_page2.json", "w"), indent=1, default=str)
    gone = d["pages"].pop(2)
    print("removing:", gone["id"], gone["name"])
    body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
    body["definition"] = d
    print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))
    chk = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]["definition"]
    print("after:", [(i, p["id"], p["name"]) for i, p in enumerate(chk["pages"])])
