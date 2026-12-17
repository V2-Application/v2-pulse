"""Add a 'Bulk download' card to every tab of the V01 PENDING dashboard (user 2026-10-29). Dashboard visuals cap at
5000 rows, so each card links to the matching master's CSV export (all rows): Plant wise -> co-v01-pending-plant,
Article wise -> co-v01-pending-plant-art, Bin / Delivery wise -> co-v01-pending-detail. URLs are constant columns
DL_*_URL in PULSE.V_CO_V01_PENDING_DETAIL. Patches the live definitions, re-runnable. Run with env PE / PP."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DASH = "503dd411-e366-4c33-8190-5b4502eb216b"
DS = "co_v01_pending"
# page id -> (measure key, view column, label)
CARDS = {"p1": ("dl_plant", "DL_PLANT_URL", "Plant wise - all rows (CSV)"),
         "p2": ("dl_plant_art", "DL_PLANT_ART_URL", "Plant x Article - all rows (CSV)"),
         "p3": ("dl_detail", "DL_DETAIL_URL", "Bin / Delivery detail - all rows (CSV)")}


def dataset():
    ds = next(d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS)
    have = {m["key"] for m in ds["measures"]}
    # Pulse renders a 'link' measure as a View button -> Open in new tab
    ds["measures"] += [{"key": k, "label": l, "agg": "max", "col": c, "format": "link", "time_agg": "last"}
                       for k, c, l in CARDS.values() if k not in have]
    body = {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", body))


def dashboard():
    rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
    json.dump(rep, open(os.path.join(HERE, "backup_dash_503dd411_before_bulk_dl.json"), "w"), indent=1)
    body = {k: rep[k] for k in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
    body["definition"] = rep["definition"]
    for p in body["definition"]["pages"]:
        key = CARDS[p["id"]][0]
        vs = [v for v in p["visuals"] if v["id"] != f"dl_{p['id']}"]
        top = min(v["y"] for v in vs)
        kpis = sorted([v for v in vs if v["y"] == top and v["type"] == "kpi"], key=lambda v: v["x"])
        lr = next(v for v in vs if v["id"].startswith("lastref"))
        h = lr["h"]
        for i, k in enumerate(kpis):       # 4 KPIs x 2 + download 2 + last refreshed 2 = 12
            k["x"], k["w"] = i * 2, 2
        vs.append({"id": f"dl_{p['id']}", "type": "table", "title": "Bulk download", "dims": [], "measures": [key],
                   "totals": False, "x": len(kpis) * 2, "y": top, "w": 2, "h": h})
        lr.update(x=len(kpis) * 2 + 2, y=top, w=2)
        p["visuals"] = vs
    print(pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))


def test():
    for k, _, _ in CARDS.values():
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": [], "measures": [k], "limit": 1})
        print(k, r.status_code, r.text[:200])
    r = pulse.s.get(pulse.B + "/api/v1/masters/co-v01-pending-plant/export?sort=QTY&dir=desc")
    print("plant export", r.status_code, r.headers.get("content-type"), len(r.content), "bytes,",
          r.text.count("\n"), "lines")


if __name__ == "__main__":
    dataset()
    dashboard()
    test()
