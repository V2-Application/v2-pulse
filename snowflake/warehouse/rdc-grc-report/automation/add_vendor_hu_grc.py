"""RDC GRC DAY WISE dashboard b3e9d62b: vendor-packed HU vs crate GRC (10-Nov-2026, user request).

Adds to dataset wm_rdc_grc (view PULSE.V_WM_RDC_GRC_DETAIL, see vendor_hu_grc_view.sql):
  dims  vendor_packing / grc_scan_mode / hu_grc_check / vendor_hu_via
  measures POs vendor-HU packed, docs GRC in HU / crate / mixed, POs OK / GAP, vendor HUs, HUs / crates scanned, qty
Adds the 3 slicers + columns on page 'GRC document wise' (?page=2) and a new tab 'Vendor HU vs Crate GRC (PO wise)'.
Re-runnable. Env PE / PP (Pulse login).
"""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

S, B = pulse.s, pulse.B
DS, DASH = "wm_rdc_grc", "b3e9d62b-787a-4eeb-8d18-a187e085bbe7"
HERE = os.path.dirname(os.path.abspath(__file__))
G = "Vendor HU vs crate GRC"


def D(col, key, label):
    return {"col": col, "key": key, "type": "text", "group": G, "label": label}


def M(key, label, agg, col):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": "num", "time_agg": "sum"}


DIMS = [D("VENDOR_PACKING", "vendor_packing", "Vendor packing (HU / not)"),
        D("GRC_SCAN_MODE", "grc_scan_mode", "GRC scan (vendor HU / crate)"),
        D("HU_GRC_CHECK", "hu_grc_check", "HU GRC check"),
        D("VENDOR_HU_CREATED_VIA", "vendor_hu_via", "Vendor HU created via")]
MEAS = [M("po_vhu", "POs vendor HU packed", "count_distinct", "PO_VHU_PACKED"),
        M("po_nohu", "POs not HU packed", "count_distinct", "PO_NOT_HU_PACKED"),
        M("doc_hu", "GRC docs in vendor HU", "count_distinct", "DOC_HU_GRC"),
        M("doc_crate", "GRC docs in crate", "count_distinct", "DOC_CRATE_GRC"),
        M("doc_mixed", "GRC docs mixed", "count_distinct", "DOC_MIXED_GRC"),
        M("po_ok", "POs OK (HU packed, HU GRC)", "count_distinct", "PO_OK"),
        M("po_gap", "POs GAP (HU packed, crate GRC)", "count_distinct", "PO_GAP"),
        M("vendor_hus", "Vendor HUs (PO)", "max", "VENDOR_HUS_PO"),
        M("hus_scanned", "HUs scanned at GRC", "sum", "HUS_SCANNED"),
        M("vhus_scanned", "Vendor HUs scanned", "sum", "VENDOR_HUS_SCANNED"),
        M("crates_scanned", "Crates scanned at GRC", "sum", "CRATES_SCANNED"),
        M("hu_scan_qty", "Qty scanned in HU", "sum", "HU_SCAN_QTY"),
        M("crate_scan_qty", "Qty scanned in crate", "sum", "CRATE_SCAN_QTY")]
NEW_SL = ["vendor_packing", "grc_scan_mode", "hu_grc_check"]


def dataset():
    ds = next(d for d in S.get(B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS)
    json.dump(ds, open(os.path.join(HERE, "backup_dataset_wm_rdc_grc_20261110.json"), "w"), indent=1, default=str)
    ds["dimensions"] = [d for d in ds["dimensions"] if d["key"] not in {x["key"] for x in DIMS}] + DIMS
    ds["measures"] = [m for m in ds["measures"] if m["key"] not in {x["key"] for x in MEAS}] + MEAS
    body = {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}
    r = S.put(B + f"/api/v1/admin/bi/datasets/{DS}", json=body)
    print("dataset", r.status_code, r.text[:150])
    r.raise_for_status()


def K(i, x, title, m):
    return {"id": f"vhk{i}", "type": "kpi", "title": title, "dims": [], "measures": [m], "x": x, "y": 0, "w": 2, "h": 3}


def T(vid, title, dims, meas, y, h, sort, limit=5000):
    return {"id": vid, "type": "table", "title": title, "dims": dims, "measures": meas, "x": 0, "y": y, "w": 12, "h": h,
            "sort": {"by": sort[0], "dir": sort[1]}, "limit": limit}


def new_page(slicers):
    vis = [K(0, 0, "POs vendor HU packed", "po_vhu"), K(1, 2, "POs not HU packed", "po_nohu"),
           K(2, 4, "POs OK - HU GRC", "po_ok"), K(3, 6, "POs GAP - crate / mixed GRC", "po_gap"),
           K(4, 8, "GRC docs in vendor HU", "doc_hu"), K(5, 10, "GRC docs in crate", "doc_crate"),
           T("vht1", "RDC x HU GRC check", ["rdc_code", "hu_grc_check"],
             ["pos", "docs", "hus_scanned", "crates_scanned", "net_qty", "net_value"], 3, 5, ("rdc_code", "asc"), 50),
           T("vht2", "PO wise - vendor packing vs GRC scan (pick GAP in 'HU GRC check' to see misses)",
             ["grc_date", "rdc_code", "po", "vendor_name", "mat_doc", "vendor_packing", "grc_scan_mode", "hu_grc_check"],
             ["vendor_hus", "hus_scanned", "vhus_scanned", "crates_scanned", "hu_scan_qty", "crate_scan_qty", "net_qty"],
             8, 9, ("grc_date", "desc")),
           T("vht3", "Vendor wise - HU packing and HU GRC", ["vendor_name"],
             ["pos", "po_vhu", "po_ok", "po_gap", "po_nohu", "hus_scanned", "crates_scanned", "net_qty"],
             17, 7, ("po_vhu", "desc"), 2000)]
    return {"id": "vhu", "name": "Vendor HU vs Crate GRC (PO wise)", "slicers": slicers, "visuals": vis}


def dashboard():
    rep = S.get(B + f"/api/v1/bi/reports/{DASH}").json()["data"]
    json.dump(rep, open(os.path.join(HERE, "backup_dash_b3e9d62b_20261110.json"), "w"), indent=1, default=str)
    pages = [p for p in rep["definition"]["pages"] if p["id"] != "vhu"]
    for p in pages:
        if p["name"] == "GRC document wise":
            have = [s["dim"] for s in p["slicers"]]
            p["slicers"] += [{"dim": d} for d in NEW_SL if d not in have]
            for v in p["visuals"]:
                if v["id"] == "g1":
                    v["dims"] = ["grc_date", "mat_doc", "po", "vendor_name", "vendor_packing", "grc_scan_mode", "hu_grc_check"]
                    v["measures"] = ["articles", "grc_qty", "rev_qty", "net_qty", "net_value", "vendor_hus", "hus_scanned",
                                     "crates_scanned"]
            base_sl = [s for s in p["slicers"] if s["dim"] not in ("ge_no", "line_status")]
    pages.append(new_page(base_sl))
    rep["definition"]["pages"] = pages
    body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description")}
    body["definition"] = rep["definition"]
    r = S.put(B + f"/api/v1/bi/reports/{DASH}", json=body)
    print("dashboard", r.status_code, r.text[:150])
    r.raise_for_status()
    print("tabs:", [p["name"] for p in pages], "-> new tab ?page=", len(pages) - 1)


def test():
    rep = S.get(B + f"/api/v1/bi/reports/{DASH}").json()["data"]
    ok = bad = 0
    for p in rep["definition"]["pages"]:
        if p["name"] not in ("GRC document wise", "Vendor HU vs Crate GRC (PO wise)"):
            continue
        for v in p["visuals"]:
            body = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": 5}
            if v.get("sort"):
                body["sort"] = v["sort"]
            q = S.post(B + "/api/v1/bi/query", json=body, timeout=180)
            ok += q.ok
            bad += not q.ok
            if not q.ok:
                print(p["name"], v["id"], q.status_code, q.text[:200])
    print("visuals ok", ok, "fail", bad)


if __name__ == "__main__":
    dataset()
    dashboard()
    test()
