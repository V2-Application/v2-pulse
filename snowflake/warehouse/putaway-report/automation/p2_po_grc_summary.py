"""Dashboard 2d5dcb88 tab p2 'PO wise - crate pending lines' (?page=1): user 18-11 'add a summary also,
po wise grc wise no of crate pending date wise'. Adds table ps1 (GRC date x RDC x PO x GRC no -> pending crates,
qty, value, max age) above the line-item table po1. Page filter crate_status=PENDING applies. Re-runnable. Env PE/PP."""
import sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
S, B = pulse.s, pulse.B
DASH = "2d5dcb88-68b7-4289-9d78-394909d54944"
rep = S.get(B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_2d5dcb88_p2summary_20261118.json", "w"), indent=1, default=str)
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p2")
if not p.get("filters"):
    p["filters"] = [{"dim": "crate_status", "op": "in", "values": ["PENDING"]}]
p["visuals"] = [v for v in p["visuals"] if v["id"] != "ps1"]
SUMH = 8
ps1 = dict(id="ps1", type="table", title="Summary - date wise, PO wise, GRC wise crates pending",
           dims=["grc_date", "rdc", "po", "grc_no"], measures=["crates_pend", "pend_qty", "pend_val", "max_age"],
           x=0, y=3, w=12, h=SUMH, limit=5000, sort={"by": "grc_date", "dir": "asc"})
i = next(k for k, v in enumerate(p["visuals"]) if v["id"] == "po1")
p["visuals"].insert(i, ps1)
for v in p["visuals"]:
    if v["id"] == "po1":
        v["y"] = 3 + SUMH
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description")}
body["definition"] = rep["definition"]
r = S.put(B + f"/api/v1/bi/reports/{DASH}", json=body)
print("PUT", r.status_code, r.text[:300] if not r.ok else "")
rep = S.get(B + f"/api/v1/bi/reports/{DASH}").json()["data"]
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p2")
print("page filters:", p.get("filters"))
for v in p["visuals"]:
    q = S.post(B + "/api/v1/bi/query", json={"dataset": "wm_grc_vs_putaway", "dims": v["dims"], "measures": v["measures"],
               "filters": p.get("filters") or [], "limit": 3, **({"sort": v["sort"]} if v.get("sort") else {})}, timeout=240)
    print(v["id"], v["y"], v["h"], q.status_code, q.json()["data"]["rows"][:3] if q.ok else q.text[:150])
