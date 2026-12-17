"""C-ARTICLE REPORT (user 30-11-2026): Sale tab (?page=2, id p4) - replace 'Day wise sale - last 7 days' (tday)
with 'Day wise sale - last 30 days' in the same format (Sale Date / Sale-Q / Sale-V / Discount, newest first).
View PULSE.V_CO_C_ARTICLE_BI has L30_QTY / L30_VALUE / L30_DISC / L30_DAY (TD-29..TD, c_article_sale_day.sql).
Patches the LIVE dataset + dashboard. Re-runnable. Needs env PE / PP (Pulse login, never stored)."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
H30 = 14          # grid rows for 30 day lines (7-day table was h=5)

# 1. dataset: dim l30_day + measures l30_qty / l30_value / l30_disc (labels in the same style as L-7D)
ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
json.dump(ds, open(os.path.join(HERE, "backup_ds_co_c_article_l30.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
l7d = next(d for d in ds["dimensions"] if d["key"] == "l7_day")
ds["dimensions"] = [d for d in ds["dimensions"] if d["key"] != "l30_day"] + [
    dict(l7d, key="l30_day", col="L30_DAY", label="Sale Date(L30D)")]
NEW = [{"key": k, "label": l, "agg": "sum", "col": c, "format": f, "time_agg": "sum"} for k, l, c, f in (
    ("l30_qty", "L-30D-SALE-Q", "L30_QTY", "num"), ("l30_value", "L-30D-SALE-V", "L30_VALUE", "inr"),
    ("l30_disc", "Last 30 days Discount (Rs)", "L30_DISC", "inr"))]
for n in NEW:   # copy format of the matching l7 measure so the columns look identical
    m7 = next((m for m in ds["measures"] if m["key"] == n["key"].replace("l30", "l7")), None)
    if m7:
        n["format"] = m7.get("format", n["format"])
ds["measures"] = [m for m in ds["measures"] if m["key"] not in {n["key"] for n in NEW}] + NEW
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

# 2. dashboard: tday -> last 30 days, taller; visuals below it move down
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_l30.json"), "w"), indent=1)
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p4")
v = next(v for v in p["visuals"] if v["id"] == "tday")
old_bottom = v["y"] + v["h"]
delta = max(0, H30 - v["h"])
v.update(title="Day wise sale - last 30 days", dims=["l30_day"], measures=["l30_qty", "l30_value", "l30_disc"],
         limit=30, sort={"by": "l30_day", "dir": "desc"}, h=max(v["h"], H30))
for o in p["visuals"]:
    if o is not v and o["y"] >= old_bottom:
        o["y"] += delta
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))

# 3. check
chk = next(p for p in pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]["definition"]["pages"] if p["id"] == "p4")
for o in chk["visuals"]:
    print(o["id"], o.get("title"), o["x"], o["y"], o["w"], o["h"])
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": rep["dataset"], "dims": ["l30_day"],
                 "measures": ["l30_qty", "l30_value", "l30_disc"], "limit": 30, "sort": {"by": "l30_day", "dir": "desc"}})
print("query", r.status_code, r.text[:1500])
