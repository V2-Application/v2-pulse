import json, pulse
dash = json.load(open("pulse_dash_created.json"))["data"]["id"]
rep = pulse.call("GET", f"/api/v1/bi/reports/{dash}")
d = (rep.get("data") or rep)
pages = d["definition"]["pages"]
ok = bad = 0
for p in pages:
    for v in p["visuals"]:
        body = {"dataset": "wm_rdc_veh_loading", "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100)}
        if v.get("sort"): body["sort"] = v["sort"]
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=body)
        try: j = r.json()
        except Exception: j = {}
        rows = (j.get("data") or {}).get("rows") if isinstance(j.get("data"), dict) else j.get("rows")
        n = len(rows) if rows is not None else None
        status = "OK" if r.status_code == 200 else "FAIL"
        ok += r.status_code == 200; bad += r.status_code != 200
        print(status, p["name"], v["id"], v["type"], r.status_code, "rows", n, "" if r.status_code==200 else r.text[:300])
        if v["id"] == "t1": print("   ", json.dumps(rows, default=str)[:600])
print("visuals ok", ok, "fail", bad)
for c in ["wm-rdc-veh-loading", "wm-rdc-veh-loading-summary", "wm-rdc-veh-loading-dest", "wm-rdc-veh-loading-hu"]:
    r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=5")
    print("master", c, r.status_code, r.text[:200])
