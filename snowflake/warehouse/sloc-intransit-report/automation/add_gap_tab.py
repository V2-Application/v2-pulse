"""CO-Intransit dashboard: add tab 'Major Gaps' for management review (user 2026-11-02: "add the major gap points for
management for review and action could be taken promptly").

Each in-transit HU gets ONE primary gap (PULSE.V_CO_INTRANSIT_GAP_HU, co_intransit_gap_view.sql): not invoiced, invoiced
but no gate exit, gate entry without exit, exited but not reached (>3 d), reached but GRC pending (>1 d), >10 d other,
data error - with owner, action, days stuck and priority (P1 >7 d / P2 4-7 d / P3 <=3 d).
V_CO_INTRANSIT_HU_ART carries the gap columns + per-gap HU columns (G1_HU..G7_HU) so the plant tables show one column per
gap (Pulse visuals cannot filter rows). Bulk download = master co-intransit-gap-hu (gap HUs only, CSV export).

Patches the live dataset + dashboard (re-runnable). Page goes right after Summary. Re-running register_co_intransit_pulse.py
drops it: run add_hu_docs_tab.py and then this. Run with env PE / PP."""
import json
import os

import pulse
from register_co_intransit_pulse import DS, FOLDER, NOTE, TAGS, TREE

HERE = os.path.dirname(os.path.abspath(__file__))
DASH = json.load(open(os.path.join(HERE, "pulse_co_intransit_dash.json")))["id"]
PAGE = "pg"
MASTER = ("co-intransit-gap-hu", "CO-INTRANSIT - Major Gap HUs (action list)",
          "V2RETAIL.PULSE.V_CO_INTRANSIT_GAP_HU_LIST", "GAP_DAYS",
          "One row per in-transit HU that has a gap: priority, gap point, days stuck, owner, action to take, plant from / "
          "to, invoice, gate pass / exit / entry, vehicle, transporter, qty, value.")
GAPS = ["1. Not invoiced", "2. No gate exit", "3. Entry w/o exit", "4. Exited, not reached", "5. GRC pending",
        "6. >10 days other", "7. Data error"]
NEW_DIMS = [("GAP_POINT", "gap_point", "Gap point"), ("GAP_OWNER", "gap_owner", "Gap owner (who acts)"),
            ("GAP_ACTION", "gap_action", "Action to take"), ("GAP_PRIORITY", "gap_priority", "Gap priority")]


def M(key, label, agg, col, fmt="num", time_agg="sum"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": time_agg}


NEW_MEAS = [M("gap_hus", "Gap HUs", "count_distinct", "GAP_HU"), M("gap_value", "Gap value", "sum", "GAP_VALUE", "inr"),
            M("crit_hus", "Critical HUs (P1)", "count_distinct", "CRIT_HU"),
            M("crit_value", "Critical value (P1)", "sum", "CRIT_VALUE", "inr"),
            M("max_gap_days", "Max days stuck", "max", "GAP_DAYS"),
            M("dl_gap", "Gap HUs - all rows (CSV)", "max", "DL_GAP_URL", "link", "last")]
NEW_MEAS += [M(f"g{i}_hus", GAPS[i - 1], "count_distinct", f"G{i}_HU") for i in range(1, 8)]
GCOLS = [f"g{i}_hus" for i in range(1, 8)]


def master():
    code, name, src, sort, desc = MASTER
    body = {"code": code, "name": name, "description": desc + " " + NOTE, "source_object": src,
            "layer": "central", "owner_dept": None, "steward_name": "Anupam Singh", "sensitivity": "internal",
            "status": "live", "tags": TAGS, "refresh_note": NOTE, "scope_column": None, "audience_roles": [],
            "cache_seconds": 900, "default_sort": None}
    if code not in {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}:
        print(pulse.call("POST", "/api/v1/admin/masters", body))
    print(pulse.call("POST", f"/api/v1/admin/masters/{code}/profile"))
    body["columns"] = pulse.call("GET", f"/api/v1/masters/{code}")["data"]["columns"]
    body["default_sort"] = sort
    print(pulse.call("PUT", f"/api/v1/admin/masters/{code}", body))


def dataset():
    ds = next(d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS)
    dk = {d["key"] for d in ds["dimensions"]}
    ds["dimensions"] += [{"col": c, "key": k, "type": "text", "group": "Major gaps", "label": l}
                         for c, k, l in NEW_DIMS if k not in dk]
    mk = {m["key"] for m in ds["measures"]}
    ds["measures"] += [m for m in NEW_MEAS if m["key"] not in mk]
    body = {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", body))


def dashboard():
    rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
    json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DASH}_before_gaps.json"), "w"), indent=1)
    body = {k: rep[k] for k in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
    pages = [p for p in rep["definition"]["pages"] if p["id"] != PAGE]
    p1 = next(p for p in pages if p["id"] == "p1")
    lr0 = next(v for v in p1["visuals"] if v["id"].startswith("lastref"))
    h = lr0["h"]

    def T(id, title, dims, meas, x, y, w, hh, limit=500, sort=("gap_value", "desc"), typ="table", **kw):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": hh,
             "limit": limit, **kw}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    y = 0
    vis = [T("gk0", "Gap HUs", [], ["gap_hus"], 0, y, 2, h, typ="kpi", sort=None),
           T("gk1", "Gap value", [], ["gap_value"], 2, y, 2, h, typ="kpi", sort=None),
           T("gk2", "Critical HUs (P1 >7 days)", [], ["crit_hus"], 4, y, 2, h, typ="kpi", sort=None),
           T("gk3", "Critical value (P1)", [], ["crit_value"], 6, y, 2, h, typ="kpi", sort=None),
           {"id": "dl_pg", "type": "table", "title": "Bulk download", "dims": [], "measures": ["dl_gap"],
            "totals": False, "x": 8, "y": y, "w": 2, "h": h},
           dict(lr0, id=f"lastref_{PAGE}", x=10, y=y, w=2, h=h)]
    y += h
    vis.append(T("g1", "MAJOR GAP POINTS - who must act and what to do",
                 ["gap_point", "gap_owner", "gap_action"], ["gap_hus", "gap_value", "crit_hus", "crit_value",
                                                            "max_gap_days"], 0, y, 12, 6, 20))
    y += 6
    vis += [T("g2", "Gap value by gap point", ["gap_point"], ["gap_value"], 0, y, 6, 6, 10, None, "donut"),
            T("g3", "Gap HUs by priority", ["gap_priority"], ["gap_hus"], 6, y, 6, 6, 10, None, "donut")]
    y += 6
    vis.append(T("g4", "Gap point x priority", ["gap_point", "gap_priority"],
                 ["gap_hus", "gap_value", "max_gap_days"], 0, y, 12, 6, 50, ("gap_value", "desc")))
    y += 6
    vis.append(T("g5", "Receiving plant wise - gap HUs by gap point (GRC / not-reached owners)", ["recv", "recv_role"],
                 ["gap_hus", "gap_value", "crit_hus"] + GCOLS + ["max_gap_days"], 0, y, 12, 9, 1000))
    y += 9
    vis.append(T("g6", "Sending plant wise - gap HUs by gap point (billing / dispatch owners)", ["sending_full", "send_role"],
                 ["gap_hus", "gap_value", "crit_hus"] + GCOLS + ["max_gap_days"], 0, y, 12, 9, 1000))
    y += 9
    vis.append(T("g7", "Transporter wise - gap HUs", ["transporter"],
                 ["gap_hus", "gap_value", "crit_hus", "g4_hus", "max_gap_days"], 0, y, 12, 7, 500))
    y += 7
    vis.append(T("g8", "HU action list - longest stuck first (full list: Bulk download)",
                 ["gap_priority", "gap_point", "hu", "sending", "recv_code", "invoice", "gate_exit_no", "gate_entry",
                  "vehicle", "transporter"], ["max_gap_days", "qty", "gap_value"], 0, y, 12, 14, 5000,
                 ("max_gap_days", "desc")))
    sl = [{"dim": d} for d in ("gap_point", "gap_priority", "gap_owner")] + \
         [s for s in p1["slicers"] if s["dim"] not in ("gap_point", "gap_priority", "gap_owner")]
    page = {"id": PAGE, "name": "Major Gaps", "slicers": sl, "visuals": vis}
    i = next(n for n, p in enumerate(pages) if p["id"] == "p1") + 1
    pages.insert(i, page)
    body["definition"] = dict(rep["definition"], pages=pages)
    print(pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))
    return body


def folder_link():
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    fid = next(f["id"] for f in tree["folders"] if f["name"] == FOLDER)
    code = MASTER[0].upper().replace("-", "_")
    print(pulse.call("POST", "/api/v1/admin/reports",
                     {"code": code, "name": MASTER[1], "description": MASTER[4] + " " + NOTE, "layer": "central",
                      "owner_dept": None, "kind": "link", "status": "live", "audience_roles": [], "tags": TAGS,
                      "url": f"{pulse.B}/masters/view/{MASTER[0]}?sort={MASTER[3]}&dir=desc"}))
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    if code not in have:
        print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code}))


def test(body):
    p = next(p for p in body["definition"]["pages"] if p["id"] == PAGE)
    for v in p["visuals"]:
        q = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": min(v.get("limit", 100), 5)}
        if v.get("sort"):
            q["sort"] = v["sort"]
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
        print(v["id"], r.status_code, r.text[:300])
    r = pulse.s.get(pulse.B + f"/api/v1/masters/{MASTER[0]}/export?sort=GAP_DAYS&dir=desc")
    print("export", r.status_code, r.headers.get("content-type"), len(r.content), "bytes,", r.text.count("\n"), "lines")


if __name__ == "__main__":
    master()
    dataset()
    b = dashboard()
    folder_link()
    test(b)
