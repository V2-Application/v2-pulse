"""C-ARTICLE REPORT (user 24-11-2026): tab 'Inactive store stock' = how many INACTIVE stores (SAP WRF1.SPGR1 = '01', live)
still have stock in store SLOCs other than 0007 / 0013 (all articles). Rows ROW_KIND 'INACT STK' of PULSE.V_CO_C_ARTICLE_BI
(c_article_sale_day.sql; WRF1 pulled by load_zdisc_artl.py load_wrf1). Re-runnable; run after the other add_* scripts."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
KIND = "INACT STK"
PID = "pinact"

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
for k in ("reports", "updated_at"):
    ds.pop(k, None)
dk = {d["key"] for d in ds["dimensions"]}
for col, key, label in (("INACT_SLOC", "inact_sloc", "SLOC"), ("INACT_BLOCK_FROM", "inact_block_from", "Inactive from (SAP)"),
                        ("INACT_LAST_SALE", "inact_last_sale", "Last sale date"), ("INACT_CLOSE_DT", "inact_close_dt", "Closing date (SAP)"),
                        ("INACT_PTYPE", "inact_ptype", "Plant type")):   # 24-11 store / RDC / factory / hub   # 24-11 closing data
    if key not in dk:
        ds["dimensions"].append({"col": col, "key": key, "type": "text", "group": "Inactive store stock", "label": label})
mk = {m["key"] for m in ds["measures"]}
for key, label, agg, col, fmt in (("inact_stores", "Inactive plants with stock", "count_distinct", "INACT_STK_PLANT", "num"),
                                  ("inact_q", "STK-Q (excl 0007/0013)", "sum", "INACT_Q", "num"),
                                  ("inact_v", "STK-V (excl 0007/0013)", "sum", "INACT_V", "inr"),
                                  ("inact_arts", "Article lines", "sum", "INACT_ARTS", "num"),
                                  ("inact_date", "Stock date", "max", "INACT_STK_DATE", "num"),
                                  ("inact_days", "Days since last sale", "max", "INACT_DAYS_NO_SALE", "num")):
    if key not in mk:
        ds["measures"].append({"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"})
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_inact.json"), "w"), indent=1)


def T(id, title, dims, meas, y, h, limit=100, sort=None, x=0, w=12):
    v = {"id": id, "type": "table", "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h, "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    if not dims:
        v["totals"] = False
    return v


lastref = next(v for v in rep["definition"]["pages"][0]["visuals"] if v["id"].startswith("lastref"))
M = ["inact_q", "inact_v", "inact_arts"]
vis = [{"id": "ik0", "type": "kpi", "title": "Inactive plants with stock", "dims": [], "measures": ["inact_stores"],
        "x": 0, "y": 0, "w": 3, "h": 3},
       {"id": "ik1", "type": "kpi", "title": "STK-Q (excl 0007/0013)", "dims": [], "measures": ["inact_q"], "x": 3, "y": 0, "w": 3, "h": 3},
       {"id": "ik2", "type": "kpi", "title": "STK-V (excl 0007/0013)", "dims": [], "measures": ["inact_v"], "x": 6, "y": 0, "w": 2, "h": 3},
       T("idt", "Stock date", [], ["inact_date"], 0, 3, 1, None, 8, 2),
       lastref | {"id": f"lastref_{PID}"},
       T("ist", "Inactive plant wise stock + closing (SAP WRF1 SPGR1 = 01; SLOC 0007 / 0013 excluded; all articles)",
         ["inact_ptype", "plant_code", "plant_name", "inact_block_from", "inact_last_sale"], ["inact_days"] + M, 3, 9, 200, ("inact_q", "desc")),
       T("ityp", "Plant type wise (store / RDC / factory / hub)", ["inact_ptype"], ["inact_stores"] + M, 12, 6, 10, ("inact_q", "desc"), 0, 6),
       T("isl", "SLOC wise", ["inact_sloc"], ["inact_stores"] + M, 12, 6, 50, ("inact_q", "desc"), 6, 6),
       T("ihier", "SEG / DIV wise", ["seg", "div"], ["inact_stores"] + M, 18, 7, 100, ("inact_q", "desc")),   # 24-11
       T("imaj", "SEG / DIV / SUB-DIV / MAJ_CAT wise", ["seg", "div", "sub_div", "maj_cat"], ["inact_stores"] + M, 25, 9, 1000,
         ("inact_q", "desc")),
       T("ists", "Store x SLOC", ["inact_ptype", "plant_code", "plant_name", "inact_sloc"], M, 34, 10, 1000, ("plant_code", "asc"))]
new = {"id": PID, "name": "Inactive store stock", "slicers": [{"dim": d} for d in ("inact_ptype", "plant_code", "inact_block_from", "inact_sloc", "seg", "div", "sub_div", "maj_cat")], "visuals": vis,
       "filters": [{"dim": "row_kind", "op": "in", "values": [KIND]}]}
rep["definition"]["pages"] = [p for p in rep["definition"]["pages"] if p["id"] != PID] + [new]
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))

bad = 0
for v in vis:
    q = {"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"], "limit": min(v.get("limit", 100), 50),
         "filters": new["filters"]}
    if v.get("sort"):
        q["sort"] = v["sort"]
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
    bad += r.status_code != 200
    print(v["id"], r.status_code, json.dumps(r.json()["data"]["rows"][:20], default=str)[:900] if r.ok else r.text[:300])
print("BAD", bad, "page index", len(rep["definition"]["pages"]), [p["name"] for p in rep["definition"]["pages"]])
