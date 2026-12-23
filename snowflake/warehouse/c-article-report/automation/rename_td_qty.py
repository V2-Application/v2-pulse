"""C-ARTICLE REPORT (user 23-11-2026): short sale labels on ALL tabs (dataset measure label = table column headers,
plus KPI tile titles). mr_* = the MRST tabs' own measures. Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
REN = {   # measure key -> new label
    "td_qty": "TD-Sale-Q", "mr_td_q": "TD-Sale-Q",            # was 'TD Sale Qty (pcs)' / 'SALE-Q TD (pcs)'
    "td_value": "TD-Sale-V", "mr_td_v": "TD-Sale-V",          # was 'TD Sale Value (Rs, net)' / 'SALE-V TD (Rs)'
    "l7_qty": "L-7D-SALE-Q", "mr_l7_q": "L-7D-SALE-Q",
    "l7_value": "L-7D-SALE-V", "mr_l7_v": "L-7D-SALE-V",
    "mtd_qty": "MTD-Sale-Q", "mr_mtd_q": "MTD-Sale-Q",
    "mtd_value": "MTD-Sale-V", "mr_mtd_v": "MTD-Sale-V",
    "mtd_disc": "MTD-DISC-V",
    "td_gr": "TD-G%(P-day)", "l7_gr": "L7D-G% (P-7D)", "mtd_gr": "MTD-G%(L-MTD)",
}
TITLES = {"TD Sale Qty (pcs)": "TD-Sale-Q", "TD Sale Value (Rs, net)": "TD-Sale-V", "Last 7 days Sale Qty (pcs)": "L-7D-SALE-Q",
          "Last 7 days Sale Value (Rs, net)": "L-7D-SALE-V", "MTD Sale Qty (pcs)": "MTD-Sale-Q", "MTD Sale Value (Rs, net)": "MTD-Sale-V",
          "MTD SALE-Q (pcs)": "MTD-Sale-Q", "MTD SALE-V (Rs)": "MTD-Sale-V",
          "TTL Growth % TD (vs prev day)": "TD-G%(P-day)", "TTL Growth % L7D (vs prev 7 days)": "L7D-G% (P-7D)",
          "TTL Growth % MTD (vs LMTD)": "MTD-G%(L-MTD)"}

DIMREN = {"l7_day": "Sale Date(L7D)", "season": "SEA", "seg": "SEG", "div": "DIV", "range": "RNG-SEG", "maj_cat": "MAJ_CAT"}
TPRE = {"Season wise": "SEA wise", "Division wise": "DIV wise", "Range wise": "RNG-SEG wise", "Major category wise": "MAJ_CAT wise"}   # dimension labels (column headers + slicers)
ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
for d in ds["dimensions"]:
    if d["key"] in DIMREN:
        d["label"] = DIMREN[d["key"]]
for k in ("reports", "updated_at"):
    ds.pop(k, None)
for m in ds["measures"]:
    if m["key"] in REN:
        m["label"] = REN[m["key"]]
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_tdlabels.json"), "w"), indent=1)
n = 0
for p in rep["definition"]["pages"]:
    for v in p["visuals"]:
        for a, b in TPRE.items():   # 23-11 short names in visual titles too
            if v.get("title", "").startswith(a):
                v["title"] = b + v["title"][len(a):]
                n += 1
        if v.get("title") in TITLES:
            v["title"] = TITLES[v["title"]]
            n += 1
print("tiles renamed", n)
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
for keys, f in ((["td_qty", "td_value", "l7_qty", "l7_value", "mtd_qty", "mtd_value", "mtd_disc", "td_gr", "l7_gr", "mtd_gr"], []), (["mr_td_q", "mr_td_v", "mr_l7_q", "mr_l7_v", "mr_mtd_q", "mr_mtd_v"], [{"dim": "row_kind", "op": "in", "values": ["MRST"]}])):
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": [], "measures": keys, "filters": f, "limit": 1})
    print(r.status_code, [c["label"] for c in r.json()["data"]["columns"]], r.json()["data"]["rows"])




