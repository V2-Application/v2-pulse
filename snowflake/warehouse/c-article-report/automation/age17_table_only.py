"""C-ARTICLE REPORT (user 23-11-2026): 0017 aging NOT as dashboard tiles - only as a table on Sale(MRDC) (p4).
Undoes add_0017_aging.py tiles (sg17*/ag17*/tg17<n>) and the aging columns in s4 / a2; keeps TTL-0017-STK-Q tiles.
New p4 table t17age 'Store wise 0017 aging': ST_CD, ST_NM x 0017-STK-Q, 0017-STK-V, avg age, 0-2 / 3-5 / 5+ days.
Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
AG = ["a17_age", "a17_02", "a17_35", "a17_6p"]

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_age17table.json"), "w"), indent=1)
pages = {p["id"]: p for p in rep["definition"]["pages"]}
for pid, pre, tbl in (("p1", "s", "s4"), ("p3", "a", "a2")):
    p = pages[pid]
    p["visuals"] = [v for v in p["visuals"] if not v["id"].startswith(pre + "g17")]
    v = next(v for v in p["visuals"] if v["id"] == tbl)
    v["measures"] = [m for m in v["measures"] if m not in AG]
    print(pid, tbl, len(v["measures"]), [x["id"] for x in p["visuals"]])

p = pages["p4"]
ids = [v["id"] for v in p["visuals"]]
p["visuals"] = [v for v in p["visuals"] if not (v["id"].startswith("tg17") and v["id"] != "tg17q") and v["id"] != "t17age"]
if "t17age" not in ids:   # first run: table at y=4 beside the 0017 tile, everything below moves down 4
    for v in p["visuals"]:
        if v["y"] >= 6:
            v["y"] += 4
i = next(i for i, v in enumerate(p["visuals"]) if v["id"] == "tg17q") + 1
T = {"id": "t17age", "type": "table", "title": "Store wise 0017 aging (stock should not stay in 0017)",
     "dims": ["plant_code", "plant_name"], "measures": ["stk_0017", "stk_0017_v"] + AG,
     "sort": {"by": "stk_0017", "dir": "desc"}, "limit": 1000, "x": 2, "y": 4, "w": 10, "h": 6}
p["visuals"].insert(i, T)
print("p4", sorted((v["y"], v["x"], v["id"]) for v in p["visuals"]))
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
d = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": T["dims"], "measures": T["measures"],
                                                     "limit": 5, "sort": T["sort"]}, timeout=300).json()["data"]
print([c["label"] for c in d["columns"]])
for r in d["rows"]:
    print("  ", r)
