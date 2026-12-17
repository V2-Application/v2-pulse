"""C-ARTICLE REPORT (user 23-11-2026): Sale tab 'SEA wise sale' + STR TD / L-7D / L-30D from the Snowflake MRST
C-article report (MRST rows of V_CO_C_ARTICLE_BI). Same formula as the MRST xlsb '0001_STK_AVG_STR':
(0006 + 0017 stock value) / avg daily (sale value - GM)  [TD = 1 day, L7D / 7, L30D / 30] = days of stock cover.
Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
json.dump(ds, open(os.path.join(HERE, "backup_ds_co_c_article_str.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
keys = {m["key"]: m for m in ds["measures"]}
num = next(k for k, m in keys.items() if m.get("col") == "MR_0617_V")
NEW = [{"key": k, "label": l, "agg": "sum", "col": c, "format": "inr", "time_agg": "sum"} for k, l, c in (
    ("mr_td_cogs", "TD sale - GM (Rs)", "MR_TD_COGS"), ("mr_l7_cogs_d", "L7D avg daily sale - GM (Rs)", "MR_L7_COGS_D"),
    ("mr_l30_cogs_d", "L30D avg daily sale - GM (Rs)", "MR_L30_COGS_D"))]
NEW += [{"key": k, "label": l, "agg": "ratio", "col": None, "num": num, "den": d, "format": "num", "time_agg": "sum"} for k, l, d in (
    ("str_td", "TD-STR", "mr_td_cogs"), ("str_l7", "L-7D-STR", "mr_l7_cogs_d"), ("str_l30", "L-30D-STR", "mr_l30_cogs_d"))]
ds["measures"] = [m for m in ds["measures"] if m["key"] not in {n["key"] for n in NEW}] + NEW
print("num measure", num, pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
VID = sys.argv[1] if len(sys.argv) > 1 else "tssn"   # tssn = SEA wise, tdiv = DIV wise (23-11)
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_str_{VID}.json"), "w"), indent=1)
v = next(v for p in rep["definition"]["pages"] if p["id"] == "p4" for v in p["visuals"] if v["id"] == VID)
STR = ["str_td", "str_l7", "str_l30"]
v["measures"] = [m for m in v["measures"] if m not in STR] + STR
print(v["title"], len(v["measures"]))
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"],
                                                     "limit": 20, "sort": v.get("sort")}, timeout=120)
d = r.json()["data"]
print(r.status_code, [c["label"] for c in d["columns"]][-3:])
for row in d["rows"]:
    print(row[:len(v["dims"])], row[-3:])
t = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": [], "measures": STR, "limit": 1}).json()["data"]
print("total", t["rows"])
