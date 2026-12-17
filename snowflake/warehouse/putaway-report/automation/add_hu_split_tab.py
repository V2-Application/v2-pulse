"""2026-11-04: add tab "PO GRC - HU vs Without HU" to the GRC vs Putaway dashboard (2d5dcb88).
Adds dims/measures to dataset wm_grc_vs_putaway (GET full def -> PUT) and appends/replaces page id 'hu'
in the dashboard definition (GET -> PUT, keeps every other page/tile). Re-runnable. Env PE / PP (Pulse login)."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

DASH = "2d5dcb88-68b7-4289-9d78-394909d54944"
DS = "wm_grc_vs_putaway"
HERE = os.path.dirname(os.path.abspath(__file__))


def D(col, key, label, group="GRC type"):
    return {"col": col, "key": key, "type": "text", "group": group, "label": label}


def M(key, label, agg, col):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": "num", "time_agg": "sum"}


NEW_DIMS = [D("GRC_TYPE", "grc_type", "GRC type (HU wise / without HU)"), D("VENDOR_HU", "vendor_hu", "HU no (crate 5/7/8)"),
            D("GRC_DAY", "grc_day", "GRC day (today / yesterday / earlier)")]
NEW_MEAS = [
    M("grc_po", "POs GRC done", "count_distinct", "GRC_PO"),
    M("hu_po", "POs GRC HU wise", "count_distinct", "HU_PO"),
    M("nonhu_po", "POs GRC without HU", "count_distinct", "NONHU_PO"),
    M("hus", "HUs GRC (crate 5/7/8)", "count_distinct", "HU_KEY"),
    M("nonhu_crates", "Crates GRC without HU (crate)", "count_distinct", "NONHU_CRATE_KEY"),
    M("grc_done_qty", "GRC done qty", "sum", "GRC_DONE_QTY"),
    M("hu_qty", "GRC qty HU wise", "sum", "HU_GRC_QTY"),
    M("nonhu_qty", "GRC qty without HU", "sum", "NONHU_GRC_QTY"),
    M("y_po", "Yesterday POs GRC done", "count_distinct", "Y_GRC_PO"),
    M("y_hu_po", "Yesterday POs HU wise", "count_distinct", "Y_HU_PO"),
    M("y_nonhu_po", "Yesterday POs without HU", "count_distinct", "Y_NONHU_PO"),
    M("y_hus", "Yesterday HUs GRC", "count_distinct", "Y_HU_KEY"),
    M("y_nonhu_crates", "Yesterday crates without HU", "count_distinct", "Y_NONHU_CRATE_KEY"),
    M("y_qty", "Yesterday GRC qty", "sum", "Y_GRC_QTY"),
    M("y_hu_qty", "Yesterday GRC qty HU wise", "sum", "Y_HU_GRC_QTY"),
    M("y_nonhu_qty", "Yesterday GRC qty without HU", "sum", "Y_NONHU_GRC_QTY"),
]


def dataset():
    ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
    json.dump(ds, open(os.path.join(HERE, "backup_dataset_wm_grc_vs_putaway_20261104.json"), "w"), default=str)
    for k in ("reports", "updated_at"):
        ds.pop(k, None)
    dk = {d["key"] for d in ds["dimensions"]}
    ds["dimensions"] += [d for d in NEW_DIMS if d["key"] not in dk]
    mk = {m["key"] for m in ds["measures"]}
    ds["measures"] += [m for m in NEW_MEAS if m["key"] not in mk]
    r = pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds)
    assert not (isinstance(r, dict) and r.get("detail")), r
    return ds


def T(id, title, dims, meas, x, y, w, h, sort=None, limit=1000, typ="table"):
    v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
         "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    if typ == "table":
        v["totals"] = True
    return v


def page():
    kp = [("POs GRC done", "grc_po"), ("POs HU wise", "hu_po"), ("POs without HU", "nonhu_po"),
          ("HUs GRC (crate 5/7/8)", "hus"), ("Crates without HU", "nonhu_crates")]
    vis = [{"id": f"huk{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0, "w": 2, "h": 3}
           for i, (t, m) in enumerate(kp)]
    vis.append({"id": "lastref_hu", "type": "table", "title": "Last refreshed", "dims": [], "measures": ["refreshed_at"],
                "x": 10, "y": 0, "w": 2, "h": 3, "limit": 1, "totals": False})
    vis += [
        T("hu1", "RDC wise PO GRC: HU wise vs without HU (selected GRC date)", ["rdc"],
          ["grc_po", "hu_po", "nonhu_po", "hus", "nonhu_crates", "grc_done_qty", "hu_qty", "nonhu_qty"],
          0, 3, 12, 4, ("rdc", "asc"), 10),
        T("hu2", "PO wise (selected GRC date)", ["grc_date", "rdc", "po", "ge_doc", "grc_type"],
          ["grc_done_qty", "hu_qty", "nonhu_qty", "hus", "nonhu_crates"], 0, 7, 12, 8, ("grc_done_qty", "desc"), 2000),
        T("hu3", "Day wise - PO GRC HU wise vs without HU (use date / month filter)", ["grc_date", "rdc"],
          ["grc_po", "hu_po", "nonhu_po", "hus", "nonhu_crates", "grc_done_qty", "hu_qty", "nonhu_qty"],
          0, 15, 12, 8, ("grc_date", "desc"), 2000),
    ]
    sl = [{"dim": d} for d in ("grc_month", "grc_date", "grc_day", "rdc", "grc_type", "po")]
    return {"id": "hu", "name": "PO GRC - HU vs Without HU", "slicers": sl, "visuals": vis}


def dashboard():
    rep = pulse.call("GET", f"/api/v1/bi/reports/{DASH}")
    rep = rep.get("data", rep)
    json.dump(rep, open(os.path.join(HERE, "backup_dash_2d5dcb88_20261104.json"), "w"), default=str)
    pages = [p for p in rep["definition"]["pages"] if p["id"] != "hu"] + [page()]
    rep["definition"]["pages"] = pages
    body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description",
                                "definition") if k in rep}
    r = pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body)
    assert not (isinstance(r, dict) and r.get("detail")), r
    print("tabs:", [p["name"] for p in pages], "-> new tab ?page=", len(pages) - 1)
    return pages[-1]


def test(pg):
    bad = 0
    for v in pg["visuals"]:
        q = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": min(v.get("limit", 10), 20)}
        if v.get("sort"):
            q["sort"] = v["sort"]
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
        ok = r.status_code == 200
        bad += not ok
        print(v["id"], r.status_code, r.text[:400])
    print("visuals failing:", bad)


if __name__ == "__main__":
    dataset()
    test(dashboard())
