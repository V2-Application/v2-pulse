"""07-12-2026: Store Inventory tab (page 2) - CO-TTL KPI tile (sk0, measure t_co = sum TILE_CO_CR, set on STORE row 0020 in ROWS17)
and sk1 renamed to plain TTL-STORE. Login via env PE/PP (never stored). Re-runnable."""
import os, sys, json, copy
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
os.chdir(os.path.dirname(os.path.abspath(__file__)))
DASH, DS = "05fa15fe-8cd7-4ee0-a1b8-50304c088719", "inv_loc_fmt_rows"

# 1) dataset measure
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS][0]
json.dump(ds, open("backup_ds_inv_loc_fmt_rows_pre_co_tile.json", "w", encoding="utf-8"), indent=1, default=str)
if not any(m["key"] == "t_co" for m in ds["measures"]):
    t = copy.deepcopy(next(m for m in ds["measures"] if m["key"] == "t_cl"))
    t.update({"key": "t_co", "col": "TILE_CO_CR", "label": "CO-TTL (Rs Cr)"})
    print("t_cl def:", next(m for m in ds["measures"] if m["key"] == "t_cl"))
    ds["measures"].append(t)
keep = ("code", "name", "description", "source_object", "dimensions", "measures")
body = {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}
print("dataset", pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", body) if True else None)

# 2) dashboard tile
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_co_tile.json", "w", encoding="utf-8"), indent=1, default=str)
rb = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
page = next(p for p in d["pages"] if p["name"].strip().lower().startswith("store inventory"))
vis = {v["id"]: v for v in page["visuals"]}
if "sk0" not in vis:
    t = copy.deepcopy(vis["sk1"])
    t.update({"id": "sk0", "title": "CO-TTL - company stock, same as Inventory Summary (Rs Cr)", "measures": ["t_co"]})
    page["visuals"].insert(page["visuals"].index(vis["sk1"]), t)
    vis["sk0"] = t
vis["sk1"]["title"] = "TTL-STORE - all stores (Rs Cr)"
for vid, x, w in (("sk0", 0, 3), ("sk1", 3, 3), ("sk2", 6, 2), ("sk3", 8, 2), ("sk4", 10, 2)):
    vis[vid].update({"x": x, "w": w})
rb["definition"] = d
r = pulse.s.put(pulse.B + f"/api/v1/bi/reports/{DASH}", json=rb)
print("dashboard PUT", r.status_code, r.text[:300] if r.status_code != 200 else "")

f = list(page.get("filters") or []) + [{"dim": "date", "op": "in", "values": ["2026-12-06"]}]
for m in ("t_co", "t_cl", "t_all", "t_po", "t_neg"):
    x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": [], "measures": [m], "filters": f, "limit": 10})
    print(m, x.status_code, x.json().get("data", {}).get("rows"))
