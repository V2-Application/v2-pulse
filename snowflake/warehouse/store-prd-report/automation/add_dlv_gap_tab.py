"""STORE PRD-0005 dashboard 746b5d32: tab "Delivery gap - GRT from 0001" (user 10-12-2026: delivery list made from 0001 only,
regular store GRT goes from 0005; + status PGI done / PGI pending). Snowflake only: rows ROW_TYPE 'DLV GAP' of
PULSE.V_WM_STORE_PRD_0005_BI <- GOLD.STORE_DLV_0001_GAP (build_store_dlv_0001_gap.py, refreshed in the 07:30 closing task).
Needs env PE / PP (Pulse login)."""
import json, os, sys, time
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
from compact_last_refreshed import compact_page
HERE = os.path.dirname(os.path.abspath(__file__))
DID = "746b5d32-45a9-4f47-814b-cefd1d633fd7"
PID = "p11"
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
code = rep["dataset"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_before_dlvgap.json"), "w"), indent=1)

# ---- dataset: delivery-gap labels
ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == code)
json.dump(ds, open(os.path.join(HERE, f"backup_dataset_{code}_before_dlvgap.json"), "w"), indent=1)
hk = {d["key"] for d in ds["dimensions"]}
mk = {m["key"] for m in ds["measures"]}
G = "Delivery gap (0001)"
for d in [{"col": "STOCK_TYPE", "key": "g_gap_type", "type": "text", "group": G, "label": "Gap type"},
          {"col": "DISPATCH_STAGE", "key": "g_status", "type": "text", "group": G, "label": "PGI status"},
          {"col": "DLV_CREATED_DATE", "key": "g_dlv_date", "type": "text", "group": G, "label": "Delivery creation date"},
          {"col": "EVENT_DATE", "key": "g_dlv_month", "type": "date", "grain": "month", "group": G, "label": "Delivery month"},
          {"col": "CREATED_BY", "key": "g_created_by", "type": "text", "group": G, "label": "Delivery created by"}]:
    if d["key"] not in hk:
        ds["dimensions"].append(d)
for m in [{"key": "g_qty", "agg": "sum", "col": "QTY", "label": "Delivery qty (not from 0005)"},
          {"key": "g_dlv", "agg": "count_distinct", "col": "DELIVERY", "label": "Deliveries"},
          {"key": "g_lines", "agg": "count", "col": "ARTICLE", "label": "Article lines"}]:
    if m["key"] not in mk:
        ds["measures"].append(m)
print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{code}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))

# ---- page
pages = rep["definition"]["pages"]
pages[:] = [p for p in pages if p["id"] != PID]
SL = [{"dim": d} for d in ("g_gap_type", "g_status", "g_dlv_month", "g_dlv_date", "store_code", "zone", "region", "dlv_type", "to_plant", "maj_cat")]


def T(id, title, dims, meas, y, h, limit, sort="g_qty"):
    return {"id": id, "type": "table", "title": title, "dims": dims, "measures": meas, "x": 0, "y": y, "w": 12, "h": h,
            "limit": limit, "sort": {"by": sort, "dir": "desc"}}


ks = [("Deliveries (0001 + blank)", "g_dlv"), ("Stores", "t_stores"), ("Articles", "t_arts"), ("Qty (0001 + blank)", "g_qty")]
vis = [{"id": f"dg{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3, "h": 2}
       for i, (t, m) in enumerate(ks)]
vis += [T("dgstat", "Gap type x PGI status (ISSUED FROM 0001 / SLOC BLANK)", ["g_gap_type", "g_status"], ["t_stores", "g_dlv", "g_qty"], 7, 5, 10),
        T("dgstore", "Store wise - GRT deliveries from 0001 / blank sloc (should be 0005)",
          ["g_gap_type", "store_code", "store_name", "zone", "region", "to_plant", "to_plant_name"], ["g_dlv", "t_arts", "g_qty"], 12, 8, 1000),
        T("dgmonth", "Month wise", ["g_dlv_month"], ["t_stores", "g_dlv", "g_qty"], 20, 6, 100, sort="g_dlv_month"),
        T("dglist", "Delivery list - made from 0001 / blank sloc",
          ["delivery", "g_dlv_date", "g_gap_type", "g_status", "pgi_date", "store_code", "store_name", "dlv_type", "to_plant", "to_plant_name",
           "sloc", "g_created_by"], ["t_arts", "g_lines", "g_qty"], 26, 12, 5000, sort="g_dlv_date"),
        T("dgart", "Delivery x article (full list: export)",
          ["delivery", "g_gap_type", "g_status", "store_code", "article", "article_desc", "maj_cat"], ["g_qty"], 38, 14, 5000)]
page = {"id": PID, "name": "Delivery gap - GRT not from 0005", "slicers": SL, "visuals": vis,
        "filters": [{"dim": "row_type", "op": "in", "values": ["DLV GAP"]}]}
compact_page(page)
pages.append(page)
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))

ok = 0
for v in vis:
    q = {"dataset": code, "dims": v["dims"], "measures": v["measures"], "limit": 3, "filters": page["filters"]}
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q, timeout=300)
    d = r.json().get("data") if r.status_code == 200 else None
    ok += bool(d)
    print(v["id"], r.status_code, (d["rows"][:2] if d else r.text[:300]))
    time.sleep(1.5)
print(f"{ok}/{len(vis)} visuals OK; page index {len(pages) - 1} -> ?page={len(pages) - 1}")
