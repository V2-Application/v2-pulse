"""Add a 'Bulk download' card to every tab of the Negative inventory dashboard (user 2026-10-29: "add bulk download
option", "in all tab"). Dashboard visuals cap at 5000 rows, so the card links to the masters' CSV export (all rows):
Store wise -> co-neg-inv-store, Store x MAJ CAT -> co-neg-inv-store-majcat, Detail -> co-neg-inv-detail. URLs are
constant columns DL_*_URL in PULSE.V_CO_NEG_INV_DETAIL. Patches the live definition, re-runnable. Run with env PE / PP.
Re-running register_neg_inv_pulse.py drops the cards; run this again after it."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DASH = json.load(open(os.path.join(HERE, "pulse_neg_inv_dash.json")))["id"]
DS = "co_neg_inv"
# measure key, view column, label -- all three on every tab
LINKS = [("dl_store", "DL_STORE_URL", "Store"), ("dl_store_majcat", "DL_STORE_MAJCAT_URL", "Store x MAJ CAT"),
         ("dl_detail", "DL_DETAIL_URL", "Detail")]


def dataset():
    ds = next(d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS)
    have = {m["key"] for m in ds["measures"]}
    # Pulse renders a 'link' measure as a View button -> Open in new tab
    ds["measures"] += [{"key": k, "label": l, "agg": "max", "col": c, "format": "link", "time_agg": "last"}
                       for k, c, l in LINKS if k not in have]
    body = {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", body))


def dashboard():
    rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
    json.dump(rep, open(os.path.join(HERE, "backup_dash_neg_inv_before_bulk_dl.json"), "w"), indent=1)
    body = {k: rep[k] for k in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
    body["definition"] = rep["definition"]
    for p in body["definition"]["pages"]:
        vs = [v for v in p["visuals"] if v["id"] != f"dl_{p['id']}"]
        top = min(v["y"] for v in vs)
        kpis = sorted([v for v in vs if v["y"] == top and v["type"] == "kpi"], key=lambda v: v["x"])
        lr = next(v for v in vs if v["id"].startswith("lastref"))
        h = lr["h"]
        for i, k in enumerate(kpis):       # 4 KPIs x 2 + download 2 + last refreshed 2 = 12
            k["x"], k["w"] = i * 2, 2
        vs.append({"id": f"dl_{p['id']}", "type": "table", "title": "Bulk download", "dims": [],
                   "measures": [k for k, _, _ in LINKS], "totals": False, "x": len(kpis) * 2, "y": top, "w": 2, "h": h})
        lr.update(x=len(kpis) * 2 + 2, y=top, w=2)
        p["visuals"] = vs
    print(pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))


def test():
    r = pulse.s.post(pulse.B + "/api/v1/bi/query",
                     json={"dataset": DS, "dims": [], "measures": [k for k, _, _ in LINKS], "limit": 1})
    print("card", r.status_code, r.text[-400:])
    for code, sort in (("co-neg-inv-store", "TTL_NEG_QTY"), ("co-neg-inv-detail", "TTL_NEG_QTY")):
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{code}/export?sort={sort}&dir=asc")
        print(code, "export", r.status_code, r.headers.get("content-type"), len(r.content), "bytes,",
              r.text.count("\n"), "lines")
    rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
    for p in rep["definition"]["pages"]:
        print(p["name"], [(v["id"], v["x"], v["y"], v["w"]) for v in p["visuals"] if v["y"] == 0])


if __name__ == "__main__":
    dataset()
    dashboard()
    test()
