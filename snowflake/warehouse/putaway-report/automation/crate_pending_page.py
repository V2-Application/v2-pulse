"""GRC vs Putaway dashboard 2d5dcb88, tab 'PO wise' (?page=1): user 10-11 'show only crate pending line item'.
Page filter crate_status=PENDING, table = crate line items. Re-runnable. Env PE/PP."""
import sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
S, B = pulse.s, pulse.B
DASH = "2d5dcb88-68b7-4289-9d78-394909d54944"
rep = S.get(B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_2d5dcb88_cratepend_20261110.json", "w"), indent=1, default=str)
for p in rep["definition"]["pages"]:
    if p["id"] != "p2":
        continue
    p["name"] = "PO wise - crate pending lines"
    p["filters"] = [{"dim": "crate_status", "op": "in", "values": ["PENDING"]}]
    p["slicers"] = [s for s in p["slicers"] if s["dim"] != "crate_status"]
    for v in p["visuals"]:
        if v["id"] == "pk0":
            v.update(title="Crates pending", measures=["crates_pend"])
        elif v["id"] == "pk1":
            v.update(title="POs with pending crates", measures=["po_count"])
        elif v["id"] == "pk2":
            v.update(title="Pending qty", measures=["pend_qty"])
        elif v["id"] == "pk3":
            v.update(title="Max ageing (days)", measures=["max_age"])
        elif v["id"] == "po1":
            v.update(title="Crate pending line items (latest 5,000 in the filter - use RDC / date / PO filters to narrow)",
                     dims=["grc_date", "rdc", "po", "ge_doc", "grc_no", "crate", "article", "scanned_by", "ageing_bucket"],
                     measures=["grc_qty", "scan_qty", "pend_qty", "max_age"],
                     sort={"by": "grc_date", "dir": "desc"}, limit=5000)
    print([(v["id"], v["title"]) for v in p["visuals"]])
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description")}
body["definition"] = rep["definition"]
r = S.put(B + f"/api/v1/bi/reports/{DASH}", json=body)
print("dashboard", r.status_code, r.text[:150]); r.raise_for_status()
f = [{"dim": "crate_status", "op": "in", "values": ["PENDING"]}]
for v in next(p for p in rep["definition"]["pages"] if p["id"] == "p2")["visuals"]:
    q = S.post(B + "/api/v1/bi/query", json={"dataset": "wm_grc_vs_putaway", "dims": v["dims"], "measures": v["measures"],
               "filters": f, "limit": 3, **({"sort": v["sort"]} if v.get("sort") else {})}, timeout=180)
    print(v["id"], q.status_code, (q.json()["data"]["rows"][:2] if q.ok else q.text[:200]))
