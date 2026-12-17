import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
DS, DID = "wm_zstodo5_do", json.load(open("pulse_dash_ids.json"))["do"]
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}"); rep = rep.get("data") or rep
ok = bad = 0
for p in rep["definition"]["pages"]:
    for v in p["visuals"]:
        b = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100), "filters": p.get("filters", [])}
        if v.get("sort"): b["sort"] = v["sort"]
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=b, timeout=180)
        good = r.status_code == 200 and r.json().get("ok", True)
        ok += good; bad += not good
        if not good: print("FAIL", p["id"], v["id"], r.text[:200])
        elif p["id"] in ("p11", "p12") or v["id"] == "ksap":
            rows = r.json()["data"]["rows"]
            print(p["id"], v["id"], v["title"], rows if v["type"] == "kpi" or v["id"] == "qs" else len(rows))
print("visuals ok", ok, "fail", bad)
