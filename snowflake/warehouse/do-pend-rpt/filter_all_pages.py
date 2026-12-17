"""18-11-2026 user: 'all pages' -> row_pend = PENDING page filter on every page of the 3 DO pending dashboards."""
import sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
S, B = pulse.s, pulse.B
F = {"dim": "row_pend", "op": "in", "values": ["PENDING"]}
for rid in ("e02cf15b-756f-46e5-a4a8-452f976159ef","18c4ef03-ae7d-470e-ab4f-baff767dee77","2babc04f-1d3d-4af7-bc1d-82db54a07815"):
    rep = S.get(B + f"/api/v1/bi/reports/{rid}").json()["data"]
    json.dump(rep, open(f"backup_dash_{rid[:8]}_allpages_20261118.json", "w"), indent=1, default=str)
    for p in rep["definition"]["pages"]:
        fl = [f for f in (p.get("filters") or []) if f.get("dim") != "row_pend"]
        p["filters"] = fl + [F]
    body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description")}
    body["definition"] = rep["definition"]
    r = S.put(B + f"/api/v1/bi/reports/{rid}", json=body); print(rep["name"], r.status_code, r.text[:100]); r.raise_for_status()
    ok = n = 0
    for p in rep["definition"]["pages"]:
        for v in p["visuals"]:
            n += 1
            q = S.post(B + "/api/v1/bi/query", json={"dataset": rep["dataset"], "dims": v["dims"], "measures": v["measures"],
                "filters": p["filters"], "limit": 3}, timeout=300)
            ok += q.ok
            if not q.ok: print("  FAIL", p["id"], v["id"], q.text[:150])
    print(f"  {len(rep['definition']['pages'])} pages, {ok}/{n} visuals OK")
