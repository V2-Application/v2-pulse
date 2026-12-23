"""C-ARTICLE REPORT (user 20-11-2026): Desktop xlsb MRST-C-ARTICLE-MAJ-CAT-REPORT-2026-11-17 format as dashboard tabs:
  '02-ST-SLAB'    store x disc slab
  '09-ST-MJ-SLAB' store x floor x seg / div / sub-div / MJ x season x disc slab
  '07-DC-MJ'      all stores (company) x seg / div / sub-div / MJ x season x disc slab
Each tab = Excel column groups: C-ART | SALE-V (TD / MTD / L7D(=LW) / L30D) | SALE-Q | GM-V + GM % | ST-STK-V and ST-STK-Q by
SLOC (0001 0002 0003 0004 0006 0017 0006+0017 TTL) + 0001->0017 / 0017->0006 MTD transfer qty.
Source rows ROW_KIND 'MRST' of PULSE.V_CO_C_ARTICLE_BI (GOLD.MRST_C_ART_MJ_SLAB, rebuilt daily by load_zdisc_artl.py).
Re-runnable; run after add_trf_tab.py. Needs env PE / PP (Pulse login, never stored)."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
KIND = "MRST"
G = "MRST C-ART MAJ-CAT"

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
for k in ("reports", "updated_at"):
    ds.pop(k, None)
json.dump(ds, open(os.path.join(HERE, "backup_ds_co_c_article_mrst.json"), "w"), indent=1)
dk = {d["key"] for d in ds["dimensions"]}
for col, key, label in (("ROW_KIND", "row_kind", "Row type"), ("MR_FLR", "mr_flr", "Floor")):
    if key not in dk:
        ds["dimensions"].append({"col": col, "key": key, "type": "text", "group": G, "label": label})
SUMS = [("mr_arts", "C-ART (articles)", "MR_ARTS", "num")]
for p, n in (("td", "TD"), ("mtd", "MTD"), ("l7", "L7D"), ("l30", "L30D")):
    SUMS += [(f"mr_{p}_v", f"SALE-V {n} (Rs)", f"MR_{p.upper()}_V", "inr"), (f"mr_{p}_q", f"SALE-Q {n} (pcs)", f"MR_{p.upper()}_Q", "num"),
             (f"mr_{p}_gm", f"GM-V {n} (Rs)", f"MR_{p.upper()}_GM", "inr"), (f"mr_{p}_sg", f"Sale+GM {n}", f"MR_{p.upper()}_SG", "inr")]
LOCS = [("0001", "0001"), ("0002", "0002"), ("0003", "0003"), ("0004", "0004"), ("0006", "0006"), ("0017", "0017"),
        ("0617", "0006+0017"), ("ttl", "TTL")]
for k, n in LOCS:
    SUMS += [(f"mr_{k}_v", f"ST-STK-V {n} (Rs)", f"MR_{k.upper()}_V", "inr"), (f"mr_{k}_q", f"ST-STK-Q {n} (pcs)", f"MR_{k.upper()}_Q", "num")]
SUMS += [("mr_trf_q", "MTD 0001->0017 (pcs)", "MR_MTD_TRF_Q", "num"), ("mr_rev_q", "MTD 0017->0006 (pcs)", "MR_MTD_REV_Q", "num")]
NEW = [{"key": k, "label": l, "agg": "sum", "col": c, "format": f, "time_agg": "sum"} for k, l, c, f in SUMS]
# GM % = (sale + GM) / sale - 1 = GM / sale (Pulse growth agg)
NEW += [{"key": f"mr_{p}_gmp", "label": f"GM % {n}", "agg": "growth", "col": None, "format": "pct", "time_agg": "sum",
         "num": f"mr_{p}_sg", "den": f"mr_{p}_v"} for p, n in (("td", "TD"), ("mtd", "MTD"), ("l7", "L7D"), ("l30", "L30D"))]
NEW.append({"key": "mr_asof", "label": "Data as of", "agg": "max", "col": "MR_ASOF", "format": "num", "time_agg": "sum"})
nk = {n["key"] for n in NEW}
ds["measures"] = [m for m in ds["measures"] if m["key"] not in nk] + NEW
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_mrst.json"), "w"), indent=1)

SALE = ["mr_arts"] + [f"mr_{p}_v" for p in ("td", "mtd", "l7", "l30")] + [f"mr_{p}_q" for p in ("td", "mtd", "l7", "l30")] \
       + [f"mr_{p}_gm" for p in ("td", "mtd", "l7", "l30")] + [f"mr_{p}_gmp" for p in ("td", "mtd", "l7", "l30")]          # 17
STK = [f"mr_{k}_v" for k, _ in LOCS] + [f"mr_{k}_q" for k, _ in LOCS] + ["mr_trf_q", "mr_rev_q"]                          # 18


def T(id, title, dims, meas, y, h, limit=100, sort=None, x=0, w=12):
    v = {"id": id, "type": "table", "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h, "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    if not dims:
        v["totals"] = False
    return v


lastref = next(v for v in rep["definition"]["pages"][0]["visuals"] if v["id"].startswith("lastref"))
SL = [{"dim": d} for d in ("zone", "plant_code", "mr_flr", "seg", "div", "sub_div", "maj_cat", "season", "disc_pct")]
KP = [("C-ART (articles)", "mr_arts"), ("ST-STK-Q TTL (pcs)", "mr_ttl_q"), ("MTD SALE-V (Rs)", "mr_mtd_v"),
      ("MTD SALE-Q (pcs)", "mr_mtd_q"), ("MTD GM %", "mr_mtd_gmp")]


def page(pid, name, p, dims, sort, limit):
    vis = [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0, "w": 2, "h": 3}
           for i, (t, m) in enumerate(KP)]
    vis += [lastref | {"id": f"lastref_{pid}", "x": 10, "y": 0, "w": 2, "h": 3},
            T(f"{p}asof", "Current C-article list (FLAG Y)  |  values in Rs, qty in pcs  |  GM % = GM / sale value", [], ["mr_asof"], 3, 3, 1),
            T(f"{p}sal", f"{name}  -  C-ART | SALE-V | SALE-Q | GM-V | GM %", dims, SALE, 6, 12, limit, sort),
            T(f"{p}stk", f"{name}  -  ST-STK-V | ST-STK-Q by SLOC | MTD transfer 0001->0017 / 0017->0006", dims, STK, 18, 12, limit, sort)]
    return {"id": pid, "name": name, "slicers": SL, "visuals": vis, "filters": [{"dim": "row_kind", "op": "in", "values": [KIND]}]}


new_pages = [page("p7", "02-ST-SLAB", "m2", ["plant", "disc_pct"], ("plant", "asc"), 5000),
             page("p8", "09-ST-MJ-SLAB", "m9", ["plant", "mr_flr", "seg", "div", "sub_div", "maj_cat", "season", "disc_pct"],
                  ("plant", "asc"), 5000)]   # 20-11 user: TWO tabs only (07-DC-MJ dropped)
pages = [p for p in rep["definition"]["pages"] if p["id"] not in ("p7", "p8", "p9")] + new_pages
rep["definition"]["pages"] = pages
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))

bad = 0
for pg in new_pages:
    for v in pg["visuals"]:
        q = {"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"], "limit": min(v.get("limit", 100), 5),
             "filters": pg["filters"]}
        if v.get("sort"):
            q["sort"] = v["sort"]
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
        bad += r.status_code != 200
        print(pg["id"], v["id"], r.status_code, json.dumps(r.json()["data"]["rows"][:2], default=str)[:300] if r.ok else r.text[:300])
print("BAD", bad, [(i, p["name"]) for i, p in enumerate(pages)])
