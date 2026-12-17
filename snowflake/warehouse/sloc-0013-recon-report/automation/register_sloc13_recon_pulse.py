"""Register SLOC 0013 RECON REPORT on V2Pulse (Reports > tree=custom:inventory): SLOC 0007 + 0013 reconciliation since the
30.10.2024 write-off (PI 701/702 in SLOC 0007; 0007 then closed and its stock moved to 0013) - write-off, opening after it,
in/out movements by type and partner SLOC, current ET stock, plant and product hierarchy.
Masters, BI dataset, dashboard (with bulk download card), folder + link reports. Data: PULSE views over
GOLD.SLOC_0013_RECON_ART / _MONTH (recon_0013_pulse_views.sql), rebuilt by Snowflake task GOLD.TASK_SLOC_0013_RECON 07:00 IST.
Run with env PE (emp code) / PP (V2 Parivar password)."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
from compact_last_refreshed import MEAS as REFRESHED_MEAS  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "custom:inventory"
FOLDER = "SLOC 0013 RECON REPORT"
DS = "co_sloc13_recon"
NOTE = ("SLOC 0013 reconciliation for write-off. The last write-off was the physical inventory (701/702) in SLOC 0007 on "
        "30.10.2024; 0007 was then closed and its stock moved to 0013, so 0007 + 0013 are reconciled as one location. "
        "OPENING = stock left at end of 30.10.2024 (after the write-off) = current ET stock - net movements. IN / OUT = SAP "
        "material documents since 31.10.2024 by movement type and partner SLOC; 0007 -> 0013 transfers are shown separately and "
        "not counted as IN / OUT. CLOSING = SAP ET stock (Snowflake BRONZE.ET_STOCK_DATA), latest stock date. "
        "Opening value is at the current rate (311 transfers carry no value). Refreshed daily 07:00 IST.")
TAGS = ["inventory", "sloc 0013", "sloc 0007", "write off", "reconciliation", "et stock"]
MASTERS = [
    ("co-sloc13-recon-plant", "SLOC 0013 RECON - Plant wise", "V2RETAIL.PULSE.V_CO_SLOC13_RECON_PLANT", "CLOSING_QTY",
     "One row per plant: 30.10.2024 write-off (701/702 qty, value), opening 0007 / 0013, 0007->0013 transfer, IN and OUT by movement type and partner SLOC, closing 0007 / 0013 qty and value (+ve / -ve), check vs ET 31.03.2025."),
    ("co-sloc13-recon-plant-majcat", "SLOC 0013 RECON - Plant x MAJ CAT", "V2RETAIL.PULSE.V_CO_SLOC13_RECON_PLANT_MAJCAT", "CLOSING_QTY",
     "Plant x SEG / DIV / SUB DIV / MAJ CAT: write-off, opening, in, out, closing qty and value."),
    ("co-sloc13-recon-month", "SLOC 0013 RECON - Plant month roll", "V2RETAIL.PULSE.V_CO_SLOC13_RECON_MONTH", "PLANT",
     "Plant x month: opening, in, out, net, closing (0007 + 0013), plus the 0007 -> 0013 transfer in the month."),
    ("co-sloc13-recon-mvt", "SLOC 0013 RECON - Movement type x month", "V2RETAIL.PULSE.V_CO_SLOC13_RECON_MVT", "QTY",
     "Plant x month x SLOC x movement type x direction x partner SLOC: qty and document count (INTERNAL = 0007/0013 transfer)."),
    ("co-sloc13-recon-detail", "SLOC 0013 RECON - Detail (plant x article)", "V2RETAIL.PULSE.V_CO_SLOC13_RECON_DETAIL", "CLOSING_QTY",
     "Plant x article: write-off, opening, every in / out bucket, closing qty and value, rate."),
]
LINKS = [("dl_plant", "DL_PLANT_URL", "Plant"), ("dl_plant_majcat", "DL_PLANT_MAJCAT_URL", "Plant x MAJ CAT"),
         ("dl_month", "DL_MONTH_URL", "Plant month")]


def masters():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code, name, src, sort, desc in MASTERS:
        body = {"code": code, "name": name, "description": desc + " " + NOTE, "source_object": src,
                "layer": "central", "owner_dept": None, "steward_name": "Anupam Singh",
                "sensitivity": "internal", "status": "live", "tags": TAGS,
                "refresh_note": NOTE, "scope_column": None, "audience_roles": [], "cache_seconds": 900,
                "default_sort": None}
        if code not in existing:
            print(pulse.call("POST", "/api/v1/admin/masters", body))
        print(pulse.call("POST", f"/api/v1/admin/masters/{code}/profile"))
        full = pulse.call("GET", f"/api/v1/masters/{code}")
        body["columns"] = full["data"]["columns"]
        body["default_sort"] = sort
        print(pulse.call("PUT", f"/api/v1/admin/masters/{code}", body))


def D(col, key, label, group, typ="text"):
    return {"col": col, "key": key, "type": typ, "group": group, "label": label}


def M(key, label, agg, col, fmt="num", time_agg="sum"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": time_agg}


def dataset():
    dims = [D("ZONE", "zone", "Zone", "Plant"), D("REGION", "region", "Region", "Plant"), D("STATE", "state", "State", "Plant"),
            D("PLANT_TYPE", "plant_type", "Plant type", "Plant"), D("PLANT", "plant_code", "Plant code", "Plant"),
            D("PLANT_DISP", "plant", "Plant", "Plant"), D("WO_STATUS", "wo_status", "Write-off status", "Plant"),
            D("CLOSING_SIGN", "closing_sign", "Closing +ve / -ve", "Stock"),
            D("CLOSING_DATE", "closing_date", "Closing (ET) date", "Stock"),
            D("SEG", "seg", "Segment", "Article"), D("DIV", "div", "Division", "Article"),
            D("SUB_DIV", "sub_div", "Sub division", "Article"), D("MAJ_CAT", "maj_cat", "Major category", "Article"),
            D("GEN_ARTICLE", "gen_article", "Generic article", "Article"),
            D("ARTICLE", "article", "Article", "Article"), D("ARTICLE_DESC", "article_desc", "Article description", "Article")]
    meas = [M("plants", "Plants", "count_distinct", "PLANT"), M("arts", "Articles in stock", "sum", "STOCK_LINE"),
            M("wo_701", "WO 701 qty (gain)", "sum", "WO_701_QTY"), M("wo_702", "WO 702 qty (loss)", "sum", "WO_702_QTY"),
            M("wo_net", "WO net qty", "sum", "WO_NET_QTY"),
            M("wo_701_val", "WO 701 value", "sum", "WO_701_VALUE", "inr"), M("wo_702_val", "WO 702 value", "sum", "WO_702_VALUE", "inr"),
            M("wo_net_val", "WO net value", "sum", "WO_NET_VALUE", "inr"),
            M("op_07", "Opening 0007", "sum", "OPENING_QTY_0007"), M("op_13", "Opening 0013", "sum", "OPENING_QTY_0013"),
            M("op_07_pos", "Opening 0007 +ve", "sum", "OPENING_0007_POS_QTY"), M("op_07_neg", "Opening 0007 -ve", "sum", "OPENING_0007_NEG_QTY"),
            M("op_13_pos", "Opening 0013 +ve", "sum", "OPENING_0013_POS_QTY"), M("op_13_neg", "Opening 0013 -ve", "sum", "OPENING_0013_NEG_QTY"),
            M("op_pos", "Opening +ve qty", "sum", "OPENING_POS_QTY"), M("op_neg", "Opening -ve qty", "sum", "OPENING_NEG_QTY"),
            M("op", "Opening qty", "sum", "OPENING_QTY"), M("op_val", "Opening value (cur rate)", "sum", "OPENING_VALUE_AT_RATE", "inr"),
            M("trf", "0007 -> 0013 moved", "sum", "TRF_0007_TO_0013"),
            M("in_0001", "IN 311 from 0001", "sum", "IN_311_0001"), M("in_0002", "IN 311 from 0002", "sum", "IN_311_0002"),
            M("in_0003", "IN 311 from 0003", "sum", "IN_311_0003"), M("in_oth311", "IN 311 other SLOC", "sum", "IN_311_OTH"),
            M("in_312", "IN 312 reversal", "sum", "IN_312_REV"), M("in_305", "IN 305 plant trf", "sum", "IN_305_PLANT"),
            M("in_oth", "IN other", "sum", "IN_OTH"), M("tot_in", "Total IN", "sum", "TOTAL_IN"),
            M("out_0001", "OUT 311 to 0001", "sum", "OUT_311_0001"), M("out_0002", "OUT 311 to 0002", "sum", "OUT_311_0002"),
            M("out_0003", "OUT 311 to 0003", "sum", "OUT_311_0003"), M("out_oth311", "OUT 311 other SLOC", "sum", "OUT_311_OTH"),
            M("out_312", "OUT 312 reversal", "sum", "OUT_312_REV"), M("out_303", "OUT 303 plant trf", "sum", "OUT_303_PLANT"),
            M("out_201", "OUT 201 consumption", "sum", "OUT_201_CONS"), M("out_oth", "OUT other", "sum", "OUT_OTH"),
            M("tot_out", "Total OUT", "sum", "TOTAL_OUT"), M("net", "Net movement", "sum", "NET_MOVEMENT"),
            M("cl_07", "Closing 0007", "sum", "CLOSING_QTY_0007"), M("cl_13", "Closing 0013", "sum", "CLOSING_QTY_0013"),
            M("cl", "Closing qty", "sum", "CLOSING_QTY"), M("cl_val", "Closing value", "sum", "CLOSING_VALUE", "inr"),
            M("cl_13_pos", "Closing 0013 +ve", "sum", "CLOSING_0013_POS_QTY"), M("cl_13_neg", "Closing 0013 -ve", "sum", "CLOSING_0013_NEG_QTY"),
            M("cl_pos", "Closing +ve qty", "sum", "CLOSING_POS_QTY"), M("cl_neg", "Closing -ve qty", "sum", "CLOSING_NEG_QTY"),
            M("cl_pos_val", "Closing +ve value", "sum", "CLOSING_POS_VALUE", "inr"),
            M("cl_neg_val", "Closing -ve value", "sum", "CLOSING_NEG_VALUE", "inr"),
            M("et_mar", "ET qty 31.03.2025", "sum", "ET_QTY_31MAR25"), M("der_mar", "Derived qty 31.03.2025", "sum", "DERIVED_QTY_31MAR25"),
            M("mrp", "MRP", "max", "MRP", "inr"),
            dict(REFRESHED_MEAS)]
    meas += [M(k, l, "max", c, "link", "last") for k, c, l in LINKS]
    ds = {"code": DS, "name": "SLOC 0013 RECON REPORT (0007 + 0013 since 30.10.2024 write-off)", "description": NOTE[:500],
          "source_object": "V2RETAIL.PULSE.V_CO_SLOC13_RECON_DETAIL", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


RECON = ["wo_net", "wo_net_val",   # Pulse max 20 measures per visual (701/702 split is on the Write-off tab)
         "op_07_pos", "op_07_neg", "op_07", "op_13_pos", "op_13_neg", "op_13", "op_pos", "op_neg", "op",
         "trf", "tot_in", "tot_out", "cl_07", "cl_13", "cl_pos", "cl_neg", "cl", "cl_val"]
RECON_S = ["wo_net", "op_pos", "op_neg", "op", "trf", "tot_in", "tot_out", "cl_pos", "cl_neg", "cl", "cl_val"]   # narrower tables
INS = ["in_0001", "in_0002", "in_0003", "in_oth311", "in_312", "in_305", "in_oth", "tot_in"]
OUTS = ["out_0001", "out_0002", "out_0003", "out_oth311", "out_312", "out_303", "out_201", "out_oth", "tot_out"]
WO = ["wo_701", "wo_702", "wo_net", "wo_701_val", "wo_702_val", "wo_net_val", "op_07_pos", "op_07_neg", "op_07", "cl"]
H = 3   # top row height (smallest where a 1-cell table shows its value)


def top_row(p):
    ks = [("Opening qty (30.10.2024)", "op"), ("Total IN", "tot_in"), ("Total OUT", "tot_out"), ("Closing qty (ET)", "cl")]
    vs = [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0, "w": 2, "h": H}
          for i, (t, m) in enumerate(ks)]
    vs.append({"id": f"dl{p}", "type": "table", "title": "Bulk download", "dims": [], "measures": [k for k, _, _ in LINKS],
               "totals": False, "x": 8, "y": 0, "w": 2, "h": H})
    vs.append({"id": f"lastref{p}", "type": "table", "title": "Last refreshed", "dims": [], "measures": ["refreshed_at"],
               "totals": False, "x": 10, "y": 0, "w": 2, "h": H})
    return vs


def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("cl", "desc"), typ="table"):
    v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h, "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    return v


def dashboard():
    SL = [{"dim": d} for d in ("zone", "region", "state", "plant_type", "plant_code", "wo_status", "closing_sign",
                               "seg", "div", "sub_div", "maj_cat")]
    y = H
    p1 = top_row("a") + [
        T("a1", "Closing qty by write-off status", ["wo_status"], ["cl"], 0, y, 4, 6, 10, None, "donut"),
        T("a2", "Zone wise recon", ["zone"], ["plants", *RECON_S], 4, y, 8, 6, 50),
        T("a3", "Plant wise recon: write-off 30.10.2024 > opening 0007 / 0013 (+ve, -ve) > moved 0007-0013 > in > out > closing (+ve, -ve)",
          ["plant", "wo_status"], RECON, 0, y + 6, 12, 14, 1000)]
    p2 = top_row("b") + [
        T("b1", "IN by movement type / partner SLOC - plant wise", ["plant", "zone"], INS, 0, y, 12, 10, 1000, ("tot_in", "desc")),
        T("b2", "OUT by movement type / partner SLOC - plant wise", ["plant", "zone"], OUTS, 0, y + 10, 12, 10, 1000,
          ("tot_out", "asc"))]
    p3 = top_row("c") + [
        T("c1", "Write-off 30.10.2024 (SLOC 0007 PI) by status", ["wo_status"], ["plants", *WO], 0, y, 12, 4, 10, None),
        T("c2", "Write-off 30.10.2024 - plant wise", ["plant", "zone", "wo_status"], WO, 0, y + 4, 12, 14, 1000,
          ("wo_net_val", "asc"))]
    p4 = top_row("d") + [
        T("d1", "Product hierarchy (seg > div > sub div > maj cat)", ["seg", "div", "sub_div", "maj_cat"],
          ["arts", *RECON_S], 0, y, 12, 12, 1000),
        T("d2", "Plant x MAJ CAT", ["plant_code", "maj_cat"], ["arts", *RECON_S], 0, y + 12, 12, 10, 5000)]
    p5 = top_row("e") + [
        T("e1", "Plant x article (top 5000 by closing qty; full list in master)",
          ["plant_code", "article", "article_desc", "maj_cat", "closing_sign"],
          ["mrp", "wo_net", "op_07", "op_13", "op", "trf", "tot_in", "tot_out", "cl", "cl_val"], 0, y, 12, 14, 5000)]
    pages = [{"id": "p1", "name": "Plant recon", "slicers": SL, "visuals": p1},
             {"id": "p2", "name": "IN / OUT detail", "slicers": SL, "visuals": p2},
             {"id": "p3", "name": "Write-off 30.10.2024", "slicers": SL, "visuals": p3},
             {"id": "p4", "name": "Product hierarchy", "slicers": SL, "visuals": p4},
             {"id": "p5", "name": "Article wise", "slicers": SL, "visuals": p5}]
    rep = {"name": "SLOC 0013 recon report", "category": "Inventory", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": "SLOC 0007 + 0013 since the 30.10.2024 write-off: write-off, opening, in / out by movement type, current ET stock.",
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_sloc13_recon_dash.json")
    if os.path.exists(f):   # re-run: update the existing dashboard
        did = json.load(open(f))["id"]
        print(pulse.call("PUT", f"/api/v1/bi/reports/{did}", rep))
        return did
    r = pulse.call("POST", "/api/v1/bi/reports", rep)
    did = (r.get("data") or r)["id"]
    json.dump({"id": did}, open(f, "w"))
    return did


def folder(dash_id):
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    fid = next((f["id"] for f in tree["folders"] if f["name"] == FOLDER), None)
    if not fid:
        r = pulse.call("POST", "/api/v1/reports/folders",
                       {"tree": TREE, "parent_id": None, "name": FOLDER, "sort_order": 910, "audience_roles": [],
                        "description": "SLOC 0007 + 0013 reconciliation since the 30.10.2024 write-off, for the next write-off."})
        print(r)
        fid = (r.get("data") or r)["id"]
    links = [("CO_SLOC13_RECON_DASHBOARD", "SLOC 0013 recon report - Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir=desc")
              for c, n, _, s, _ in MASTERS]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE[:500], "layer": "central", "owner_dept": None,
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code}))
    return fid


def test(dash_id):
    rep = pulse.call("GET", f"/api/v1/bi/reports/{dash_id}")
    ok = bad = 0
    for p in (rep.get("data") or rep)["definition"]["pages"]:
        for v in p["visuals"]:
            body = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100)}
            if v.get("sort"):
                body["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=body)
            ok += r.status_code == 200; bad += r.status_code != 200
            if r.status_code != 200:
                print("FAIL", p["name"], v["id"], r.text[:300])
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["wo_status"],
                                                          "measures": ["wo_net", "op", "tot_in", "tot_out", "cl", "cl_val"], "limit": 5})
    print("by wo status:", r.text[:700])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=2")
        print("master", c, r.status_code, r.text[:120])


if __name__ == "__main__":
    masters()
    dataset()
    d = dashboard()
    print("dashboard", d)
    print("folder", folder(d))
    test(d)
