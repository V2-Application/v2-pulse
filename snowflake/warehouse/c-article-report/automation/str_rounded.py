"""C-ARTICLE REPORT (user 23-11-2026): STR without decimals, rounded (72.95 -> 73). Pulse cannot round a ratio, so
STR is pre-computed in V_CO_C_ARTICLE_BI (ROW_KIND 'STR', c_article_sale_day.sql) at the table grains:
SEA wise sale (tssn) <- STR_SEA_*, DIV wise sale (tdiv) <- STR_DIV_*, read with agg max. All-India figure;
slicers on other dims blank it. Replaces the live ratio measures str_td/str_l7/str_l30 (add_sea_str.py) in both tables.
Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
LBL = {"td": "TD-STR", "l7": "L-7D-STR", "l30": "L-30D-STR"}
OLD = ["str_td", "str_l7", "str_l30"]

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
json.dump(ds, open(os.path.join(HERE, "backup_ds_co_c_article_strround.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
NEW = [{"key": f"str_{g}_{p}", "label": l, "agg": "max", "col": f"STR_{g.upper()}_{p.upper()}", "format": "num", "time_agg": "sum"}
       for g in ("sea", "div", "maj", "mrp", "plt") for p, l in LBL.items()]
ds["measures"] = [m for m in ds["measures"] if m["key"] not in {n["key"] for n in NEW}] + NEW
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_strround.json"), "w"), indent=1)
P4 = {"visuals": [v for p in rep["definition"]["pages"] if p["id"] in ("p4", "p1") for v in p["visuals"]]}   # 23-11 + p1/s4 (Plant wise, STR_PLT_*)
for vid, g in (("tssn", "sea"), ("tdiv", "div"), ("tmaj", "maj"), ("tmrp", "mrp"), ("s4", "plt")):
    v = next(v for v in P4["visuals"] if v["id"] == vid)
    new = [f"str_{g}_{p}" for p in LBL]
    v["measures"] = new + [m for m in v["measures"] if m not in OLD and m not in new]   # 23-11 user: STR first, before sale
    print(vid, v["measures"][-3:], len(v["measures"]))
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
for vid in ("tssn", "tdiv", "tmaj", "tmrp", "s4"):
    v = next(v for v in P4["visuals"] if v["id"] == vid)
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"],
                                                         "limit": 8, "sort": v.get("sort")}, timeout=120)
    d = r.json()["data"]
    print(vid, r.status_code, [c["label"] for c in d["columns"]][-3:])
    for row in d["rows"]:
        print("  ", row[:len(v["dims"]) + 3])
