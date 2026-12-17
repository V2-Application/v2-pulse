import sys, json, os, getpass
if not os.environ.get("PE"):
    os.environ["PE"] = input("Emp code: ")
if not os.environ.get("PP"):
    os.environ["PP"] = getpass.getpass("V2 Parivar password: ")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\GE GRC PENDING REPORT\automation")
import pulse
DID = "3dbf57be-b64a-412e-a462-1b14c1a96ad1"
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DID}").json()["data"]
json.dump(rep, open(r"C:\Users\anupam.singh\Desktop\HUB PRD REPORT\automation\backup_dash_3dbf57be_20261024_kpi.json", "w"))
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
d = body["definition"]
# 4+ days HU always red ("bad"): good=down with threshold -1 -> any count >= 0 is bad
d["colors"] = {**(d.get("colors") or {}), "hu_4p": {"good": "down", "at": [-1], "arrow": False}}
TILES = [("TTL HU COUNT", ["hu_count", "value"]), ("0-3 DAYS HU", ["hu_0_3", "value_0_3"]),
         ("4+ DAYS HU", ["hu_4p", "value_4p"]), ("TTL Value", ["value", "qty"]), ("Avg aging (days)", ["avg_age", "max_age"])]
for p in d["pages"]:
    kp = [v for v in p["visuals"] if v["type"] == "kpi"]
    if not kp:
        continue
    y, h, pre = kp[0]["y"], kp[0]["h"], kp[0]["id"][:-1]
    p["visuals"] = [v for v in p["visuals"] if v["type"] != "kpi"]
    p["visuals"][:0] = [{"id": f"{pre}{i}", "type": "kpi", "title": t, "dims": [], "measures": m, "x": i * 2, "y": y,
                         "w": 2, "h": h} for i, (t, m) in enumerate(TILES)]
    for v in p["visuals"]:
        if v["id"].startswith("lastref"):
            v.update(x=10, w=2)
ds = next(x for x in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if x["code"] == "wm_hub_prd")
for k in ("reports", "updated_at"):
    ds.pop(k, None)
for m in ds["measures"]:
    if m["key"] == "value":
        m["label"] = "TTL Value"
print("dataset", pulse.call("PUT", "/api/v1/admin/bi/datasets/wm_hub_prd", ds))
r = pulse.s.put(pulse.B + f"/api/v1/bi/reports/{DID}", json=body)
print("PUT", r.status_code, r.text[:200])
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DID}").json()["data"]
print("colors", rep["definition"].get("colors"))
ok = bad = 0
for p in rep["definition"]["pages"]:
    for v in p["visuals"]:
        b = {"dataset": "wm_hub_prd", "dims": [] if v["type"] == "kpi" else v["dims"], "measures": v["measures"], "limit": v.get("limit", 100)}
        if v.get("sort"): b["sort"] = v["sort"]
        rr = pulse.s.post(pulse.B + "/api/v1/bi/query", json=b)
        ok += rr.status_code == 200; bad += rr.status_code != 200
        if p["id"] == "p1" and v["type"] == "kpi":
            print(v["title"], rr.json()["data"]["rows"])
print("visuals ok", ok, "fail", bad)
