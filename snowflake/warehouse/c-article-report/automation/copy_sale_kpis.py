"""C-ARTICLE REPORT (user 23-11-2026): same KPI tiles as the Sale tab (p4) on Plant wise (p1) and Article wise (p3).
Row 0: TD-Sale-Q, TD-Sale-V, L-7D-SALE-Q, MTD-Sale-Q, MTD-Sale-V, Last refreshed.
Row 2: TD-G%, L7D-G%, MTD-G%, TTL Stock Qty, TTL Stock Value, TTL-0017-STK-Q.  Row 4: Plants.  Table from y=6.
Re-runnable. Needs env PE / PP."""
import copy, json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
SRC = ["tk0", "tk1", "tk2", "tk3", "tk4", "tg0", "tg1", "tg2"]

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_copysalekpi.json"), "w"), indent=1)
pages = {p["id"]: p for p in rep["definition"]["pages"]}
src = {v["id"]: v for v in pages["p4"]["visuals"]}
for pid, pre, tbl in (("p1", "s", "s4"), ("p3", "a", "a2")):
    p = pages[pid]
    p["visuals"] = [v for v in p["visuals"] if not v["id"].startswith(pre + "x")]   # drop earlier copies
    ids = {v["id"]: v for v in p["visuals"]}
    new = []
    for sid in SRC:
        v = copy.deepcopy(src[sid])
        v["id"] = pre + "x" + sid
        new.append(v)
    p["visuals"] = new + p["visuals"]
    ids.update({v["id"]: v for v in new})
    k = pre + "k"   # sk*/ak*: 2 Plants, 3 TTL qty, 4 TTL value, 5 0017
    L = {pre + "xtk0": (0, 0), pre + "xtk1": (2, 0), pre + "xtk2": (4, 0), pre + "xtk3": (6, 0), pre + "xtk4": (8, 0),
         f"lastref_{pid}": (10, 0),
         pre + "xtg0": (0, 2), pre + "xtg1": (2, 2), pre + "xtg2": (4, 2), k + "3": (6, 2), k + "4": (8, 2), k + "5": (10, 2),
         k + "2": (0, 4)}
    for vid, (x, y) in L.items():
        ids[vid].update(x=x, y=y, w=2, h=2)
    ids[tbl]["y"] = 6
    for vid in (k + "3", k + "4"):   # same titles as the Sale tab tiles
        ids[vid]["title"] = src["tsk0" if vid.endswith("3") else "tsk1"]["title"]
    print(pid, sorted((v["y"], v["x"], v["id"], v.get("title")) for v in p["visuals"]))
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
d = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": [],
                 "measures": [m for s in SRC for m in src[s]["measures"]], "limit": 1}, timeout=180).json()["data"]
print([c["label"] for c in d["columns"]], d["rows"])
