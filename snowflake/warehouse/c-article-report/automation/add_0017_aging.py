"""C-ARTICLE REPORT (user 23-11-2026): 0017 stock aging (stock should not sit in 0017).
Snowflake: ROW_KIND 'AGE 0017' rows in V_CO_C_ARTICLE_BI (c_article_sale_day.sql) - FIFO age of 0017 stock vs 0001->0017 receipts.
Measures: 0017-AVG-AGE (days) = ratio(A17_QD, A17_Q); 0017-0-2D-Q / 0017-3-5D-Q / 0017-5+D-Q (6+ days).
Tiles on p1 (STORE WISE-MRST), p3 (Store Art Wise), p4 (Sale(MRDC), + TTL-0017-STK-Q tile); columns after 0017-STK-Q in s4 / a2.
Re-runnable. Needs env PE / PP."""
import copy, json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
AG = ["a17_age", "a17_02", "a17_35", "a17_6p"]

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
json.dump(ds, open(os.path.join(HERE, "backup_ds_co_c_article_age17.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
NEW = [{"key": "a17_q", "label": "0017-AGED-Q", "agg": "sum", "col": "A17_Q", "format": "num", "time_agg": "sum"},
       {"key": "a17_qd", "label": "0017-QTY-DAYS", "agg": "sum", "col": "A17_QD", "format": "num", "time_agg": "sum"},
       {"key": "a17_age", "label": "0017-AVG-AGE (days)", "agg": "ratio", "col": None, "num": "a17_qd", "den": "a17_q", "format": "num", "time_agg": "sum"},
       {"key": "a17_02", "label": "0017-0-2D-Q", "agg": "sum", "col": "A17_Q02", "format": "num", "time_agg": "sum"},
       {"key": "a17_35", "label": "0017-3-5D-Q", "agg": "sum", "col": "A17_Q35", "format": "num", "time_agg": "sum"},
       {"key": "a17_6p", "label": "0017-5+D-Q", "agg": "sum", "col": "A17_Q6P", "format": "num", "time_agg": "sum"}]
ds["measures"] = [m for m in ds["measures"] if m["key"] not in {n["key"] for n in NEW}] + NEW
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_age17.json"), "w"), indent=1)
pages = {p["id"]: p for p in rep["definition"]["pages"]}
TT = {"a17_age": "0017-AVG-AGE (days)", "a17_02": "0017 STK 0-2 DAYS", "a17_35": "0017 STK 3-5 DAYS", "a17_6p": "0017 STK 5+ DAYS"}


def tile(vid, m, title, x, y):
    return {"id": vid, "type": "kpi", "title": title, "dims": [], "measures": [m], "x": x, "y": y, "w": 2, "h": 2}


# p1 / p3: row y=4 = Plants (x0) + 4 aging tiles
for pid, pre, tbl in (("p1", "s", "s4"), ("p3", "a", "a2")):
    p = pages[pid]
    p["visuals"] = [v for v in p["visuals"] if not v["id"].startswith(pre + "g17")]
    i = next(i for i, v in enumerate(p["visuals"]) if v["id"] == pre + "k2") + 1
    p["visuals"][i:i] = [tile(f"{pre}g17{j}", m, TT[m], 2 + 2 * j, 4) for j, m in enumerate(AG)]
    v = next(v for v in p["visuals"] if v["id"] == tbl)
    ms = [m for m in v["measures"] if m not in AG]
    j = ms.index("stk_0017") + 1
    v["measures"] = ms[:j] + AG + ms[j:]
    assert len(v["measures"]) <= 20, (tbl, len(v["measures"]))
    print(pid, tbl, len(v["measures"]))

# p4: new row y=4 (everything at y>=4 moves down 2): TTL-0017-STK-Q + 4 aging tiles
p = pages["p4"]
had = any(v["id"].startswith("tg17") for v in p["visuals"])
p["visuals"] = [v for v in p["visuals"] if not v["id"].startswith("tg17")]
if not had:
    for v in p["visuals"]:
        if v["y"] >= 4:
            v["y"] += 2
i = next(i for i, v in enumerate(p["visuals"]) if v["id"] == "tsk1") + 1
p["visuals"][i:i] = [tile("tg17q", "stk_0017", "TTL-0017-STK-Q", 0, 4)] + [tile(f"tg17{j}", m, TT[m], 2 + 2 * j, 4) for j, m in enumerate(AG)]
print("p4", sorted((v["y"], v["x"], v["id"]) for v in p["visuals"])[:16])

body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
d = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": [], "measures": ["stk_0017", "a17_q"] + AG, "limit": 1}, timeout=180).json()["data"]
print([c["label"] for c in d["columns"]], d["rows"])
v = next(v for v in pages["p1"]["visuals"] if v["id"] == "s4")
d = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"], "limit": 4, "sort": v.get("sort")}, timeout=300).json()["data"]
j = v["measures"].index("stk_0017") + len(v["dims"])
print([c["label"] for c in d["columns"]][j:j + 5])
for r in d["rows"]:
    print("  ", r[:2], r[j:j + 5])
