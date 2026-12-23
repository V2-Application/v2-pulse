"""Dashboard 2d5dcb88 tab p1 'Summary' (?page=0): user 18-11 'add value in summary tab also'.
KPI Pending value (sk4) + GRC value / Pending value columns in t1 (RDC wise) and t2 (Date wise). Re-runnable. Env PE/PP."""
import sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
S, B = pulse.s, pulse.B
DASH = "2d5dcb88-68b7-4289-9d78-394909d54944"
rep = S.get(B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_2d5dcb88_p1value_20261118.json", "w"), indent=1, default=str)
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p1")
V = {v["id"]: v for v in p["visuals"]}
if "sk4" not in V:
    p["visuals"].insert(3, dict(id="sk4", type="kpi", title="Pending value", dims=[], measures=["pend_val"], x=6, y=0, w=2, h=3))
    V = {v["id"]: v for v in p["visuals"]}
for i, x in (("sk0", 0), ("sk1", 2), ("sk2", 4), ("sk4", 6), ("sk3", 8)):   # KPI row 2 each + last refreshed at 10
    V[i].update(x=x, w=2)
for t in ("t1", "t2"):
    m = V[t]["measures"]
    if "grc_val" not in m:
        m.insert(m.index("grc_qty") + 1, "grc_val")
    if "pend_val" not in m:
        m.insert(m.index("pend_qty") + 1, "pend_val")
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description")}
body["definition"] = rep["definition"]
r = S.put(B + f"/api/v1/bi/reports/{DASH}", json=body); print("dashboard", r.status_code, r.text[:120]); r.raise_for_status()
for v in p["visuals"]:
    q = S.post(B + "/api/v1/bi/query", json={"dataset": "wm_grc_vs_putaway", "dims": v["dims"], "measures": v["measures"],
               "filters": p.get("filters") or [], "limit": 2, **({"sort": v["sort"]} if v.get("sort") else {})}, timeout=240)
    print(v["id"], v["x"], v["w"], q.status_code, q.json()["data"]["rows"][:2] if q.ok else q.text[:150])
