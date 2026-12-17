"""Re-apply page filter crate_status=PENDING on tabs p2 and sm of dashboard 2d5dcb88 (lost after 10-11). Env PE/PP."""
import sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
S, B = pulse.s, pulse.B
DASH = "2d5dcb88-68b7-4289-9d78-394909d54944"
F = [{"dim": "crate_status", "op": "in", "values": ["PENDING"]}]
rep = S.get(B + f"/api/v1/bi/reports/{DASH}").json()["data"]
for p in rep["definition"]["pages"]:
    if p["id"] in ("p2", "sm"):
        p["filters"] = F
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description")}
body["definition"] = rep["definition"]
r = S.put(B + f"/api/v1/bi/reports/{DASH}", json=body); print("dashboard", r.status_code, r.text[:120]); r.raise_for_status()
rep = S.get(B + f"/api/v1/bi/reports/{DASH}").json()["data"]
for p in rep["definition"]["pages"]:
    print(p["id"], p["name"], p.get("filters"))
    if p["id"] in ("p2", "sm"):
        for v in p["visuals"]:
            if v["type"] == "table" and v["dims"]:
                q = S.post(B + "/api/v1/bi/query", json={"dataset": "wm_grc_vs_putaway", "dims": v["dims"], "measures": v["measures"],
                           "filters": p["filters"], "limit": 2, **({"sort": v["sort"]} if v.get("sort") else {})}, timeout=240)
                print(" ", v["id"], q.status_code, q.json()["data"]["rows"][:2] if q.ok else q.text[:150])
