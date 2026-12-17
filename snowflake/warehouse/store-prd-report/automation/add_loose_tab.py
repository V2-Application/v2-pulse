"""STORE PRD-0005 dashboard: tab "0005 stock without HU" (user 19-11-2026: stock transferred to 0005 but HU not created,
article list with qty and value). Rows = closing 0005 stock not covered by any store-packed HU (STOCK_TYPE 'LOOSE (NOT IN HU)')."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
from compact_last_refreshed import compact_page
HERE = os.path.dirname(os.path.abspath(__file__))
DID = "746b5d32-45a9-4f47-814b-cefd1d633fd7"
PID = "p10"
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_before_loose.json"), "w"), indent=1)
pages = rep["definition"]["pages"]
pages[:] = [p for p in pages if p["id"] != PID]
SL = [{"dim": d} for d in ("store_code", "zone", "region", "store_status", "seg", "div", "sub_div", "maj_cat", "season", "article")]


def T(id, title, dims, meas, y, h, limit, sort="qty"):
    return {"id": id, "type": "table", "title": title, "dims": dims, "measures": meas, "x": 0, "y": y, "w": 12, "h": h,
            "limit": limit, "sort": {"by": sort, "dir": "desc"}}


ks = [("Stores", "stores"), ("Articles", "arts"), ("Qty without HU", "qty"), ("Value without HU", "value")]
vis = [{"id": f"lnk{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3, "h": 2}
       for i, (t, m) in enumerate(ks)]
vis += [T("lnstore", "Store wise - 0005 stock without HU", ["store_code", "store_name", "zone", "region"], ["arts", "qty", "value"], 7, 9, 1000),
        T("lncat", "Major category wise", ["seg", "div", "maj_cat"], ["stores", "arts", "qty", "value"], 16, 8, 1000),
        T("lnart", "Article list - store x article in 0005 without HU (full list: master export)",
          ["store_code", "store_name", "article", "article_desc", "maj_cat", "season"], ["qty", "value"], 24, 14, 5000)]
page = {"id": PID, "name": "0005 stock without HU", "slicers": SL, "visuals": vis,
        "filters": [{"dim": "row_type", "op": "in", "values": ["CLOSING"]},
                    {"dim": "stock_type", "op": "in", "values": ["LOOSE (NOT IN HU)"]}]}
compact_page(page)
pages.append(page)
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
import time
for v in vis:
    q = {"dataset": rep["dataset"], "dims": v["dims"], "measures": v["measures"], "limit": min(v.get("limit", 10), 5),
         "filters": page["filters"]}
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
    d = r.json().get("data") if r.status_code == 200 else None
    print(v["id"], r.status_code, (d["rows"][:2] if d else r.text[:200]))
    time.sleep(1)
print("page index", len(pages) - 1)
