"""C-ARTICLE REPORT (user 22-12-2026): tab 'C-ART INTER ST TRF' = non-selling C-articles -> nearest ST that sells them and has less
C-stock; FRESH = not on the C list there, sell without C discount. Rows ROW_KIND 'C-IST' (GOLD.C_ARTICLE_IST, c_article_ist.py).
Re-runnable, appended last so old ?page= links stay. Login: env PE / PP (not stored)."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
assert DID.startswith("ae2c1e86"), DID
PID = "pcist"
FILT = [{"dim": "row_kind", "op": "in", "values": ["C-IST"]}]

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
json.dump(ds, open(os.path.join(HERE, "backup_ds_co_c_article_ist.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
DIMS = [("IST_FROM_ST", "ist_from", "FROM-ST", "Store"), ("IST_FROM_NM", "ist_from_nm", "FROM-ST-NM", "Store"),
        ("IST_TO_ST", "ist_to", "TO-ST", "Store"), ("IST_TO_NM", "ist_to_nm", "TO-ST-NM", "Store"),
        ("IST_HUB", "ist_hub", "HUB-CD", "Store"), ("IST_HUB_NM", "ist_hub_nm", "HUB-NM", "Store"),
        ("IST_SELL_AS", "ist_sell", "SELL AS", "C-IST sell as"), ("IST_KM_BAND", "ist_band", "KM BAND", "C-IST km"),
        ("IST_SEG", "ist_seg", "SEG", "Merchandise"), ("IST_DIV", "ist_div", "DIV", "Merchandise"),
        ("IST_SUB_DIV", "ist_sub", "SUB-DIV", "Merchandise"), ("IST_MAJ_CAT", "ist_maj", "MAJ_CAT", "Merchandise"),
        ("IST_SEASON", "ist_sea", "SEA", "Merchandise"), ("IST_ART", "ist_art", "ARTICLE", "Merchandise"),
        ("IST_ART_DESC", "ist_art_nm", "ART-DESC", "Merchandise")]
MEAS = [("ist_km", "KM", "max", "IST_KM", "num"), ("ist_q", "TRF-Q", "sum", "IST_Q", "num"), ("ist_v", "TRF-MRP-V", "sum", "IST_V", "inr"),
        ("ist_fq", "FRESH-Q", "sum", "IST_FRESH_Q", "num"), ("ist_cq", "C-ART-Q", "sum", "IST_C_Q", "num"),
        ("ist_nto", "TO-ST CNT", "count_distinct", "IST_TO_ST", "num"), ("ist_nfr", "FROM-ST CNT", "count_distinct", "IST_FROM_ST", "num"),
        ("ist_mrp", "MRP", "max", "IST_MRP", "num"), ("ist_fstk", "FROM-ART-STK", "max", "IST_FROM_STK", "num"),
        ("ist_tstk", "TO-ART-STK", "max", "IST_TO_STK", "num"), ("ist_tl30", "TO-L30D-SALE-Q", "max", "IST_TO_L30", "num"),
        ("ist_fmj", "FROM MAJ_CAT C-STK", "max", "IST_FROM_MJ_C", "num"), ("ist_tmj", "TO MAJ_CAT C-STK", "max", "IST_TO_MJ_C", "num"),
        ("ist_ref", "Last refreshed", "max", "IST_REFRESHED", "num")]
mine = {d[1] for d in DIMS}
ds["dimensions"] = [d for d in ds["dimensions"] if d["key"] not in mine] + [
    {"col": c, "key": k, "type": "text", "group": g, "label": l} for c, k, l, g in DIMS]
mine = {m[0] for m in MEAS}
ds["measures"] = [m for m in ds["measures"] if m["key"] not in mine] + [
    {"key": k, "label": l, "agg": a, "col": c, "format": f, "time_agg": "sum"} for k, l, a, c, f in MEAS]
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, "backup_dash_ae2c1e86_ist.json"), "w"), indent=1)


def kpi(i, title, m, x, w):
    return {"id": i, "type": "kpi", "title": title, "dims": [], "measures": [m], "x": x, "y": 0, "w": w, "h": 3}


def tab(i, title, dims, meas, y, h, limit, sort, x=0, w=12):
    return {"id": i, "type": "table", "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
            "limit": limit, "sort": {"by": sort[0], "dir": sort[1]}}


vis = [kpi("cik0", "TTL TRF-Q", "ist_q", 0, 2), kpi("cik1", "TRF-MRP-V", "ist_v", 2, 2), kpi("cik2", "SELL AS FRESH-Q", "ist_fq", 4, 2),
       kpi("cik3", "SELL AS C-ART-Q", "ist_cq", 6, 2), kpi("cik4", "FROM-ST CNT", "ist_nfr", 8, 2),
       {"id": "lastref_pcist", "type": "table", "title": "Last refreshed", "dims": [], "measures": ["ist_ref"], "totals": False,
        "x": 10, "y": 0, "w": 2, "h": 3, "limit": 1},
       tab("cipair", "C-ART TRF: FROM-ST -> HUB -> TO-ST (same hub stores, nearest first)", ["ist_from", "ist_from_nm", "ist_hub", "ist_hub_nm", "ist_to", "ist_to_nm"],
           ["ist_km", "ist_q", "ist_v", "ist_fq", "ist_cq"], 3, 10, 5000, ("ist_km", "asc")),
       tab("cifrom", "FROM-ST wise", ["ist_from", "ist_from_nm"], ["ist_q", "ist_v", "ist_fq", "ist_cq", "ist_nto"], 13, 9, 1000,
           ("ist_q", "desc"), 0, 6),
       tab("cimaj", "MAJ_CAT wise", ["ist_seg", "ist_div", "ist_maj"], ["ist_q", "ist_v", "ist_fq", "ist_cq"], 13, 9, 1000, ("ist_q", "desc"), 6, 6),
       tab("ciart", "Article wise TRF list (FRESH = not C-article at TO-ST, no C discount there)",
           ["ist_from", "ist_hub", "ist_to", "ist_to_nm", "ist_sell", "ist_maj", "ist_art", "ist_art_nm"],
           ["ist_km", "ist_q", "ist_mrp", "ist_v", "ist_fstk", "ist_tstk", "ist_tl30", "ist_fmj", "ist_tmj"], 22, 14, 5000, ("ist_km", "asc"))]
page = {"id": PID, "name": "C-ART INTER ST TRF", "visuals": vis, "filters": FILT,
        "slicers": [{"dim": d} for d in ("ist_hub", "ist_from", "ist_to", "ist_sell", "ist_band", "ist_seg", "ist_div", "ist_sub", "ist_maj", "ist_sea", "ist_art")]}
rep["definition"]["pages"] = [p for p in rep["definition"]["pages"] if p["id"] != PID] + [page]
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))

bad = 0
for v in vis:   # every visual, as HR17
    q = {"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"], "limit": min(v.get("limit", 100), 50),
         "filters": FILT + [{"dim": "ist_from", "op": "in", "values": ["HR17"]}]}
    if v.get("sort"):
        q["sort"] = v["sort"]
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
    bad += r.status_code != 200
    print(v["id"], r.status_code, json.dumps(r.json()["data"]["rows"][:3], default=str)[:500] if r.ok else r.text[:300])
names = [p["name"] for p in rep["definition"]["pages"]]
print("BAD", bad, "| ?page=%d" % (len(names) - 1), names)
