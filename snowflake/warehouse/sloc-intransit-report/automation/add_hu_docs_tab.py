"""CO-Intransit dashboard: add tab 'HU Documents' (user 2026-10-29): HU, invoice, delivery, gate pass, gate exit, gate
entry, qty, value, HU creation / delivery PGI / invoice creation date, plus a 'Bulk download' card -> CSV export of master
co-intransit-hu-docs (PULSE.V_CO_INTRANSIT_HU_DOCS, all rows; dashboard visuals cap at 5000).
Patches the live dataset + dashboard (re-runnable). Re-running register_co_intransit_pulse.py drops the tab: run this after.
Run with env PE / PP."""
import json
import os

import pulse
from register_co_intransit_pulse import DS, FOLDER, NOTE, TAGS, TREE

HERE = os.path.dirname(os.path.abspath(__file__))
DASH = json.load(open(os.path.join(HERE, "pulse_co_intransit_dash.json")))["id"]
MASTER = ("co-intransit-hu-docs", "CO-INTRANSIT - HU Documents", "V2RETAIL.PULSE.V_CO_INTRANSIT_HU_DOCS", "AGING_DAYS",
          "One row per in-transit HU: invoice, delivery, gate pass, gate exit, gate entry at the receiving plant, qty, "
          "value, HU creation / delivery PGI / invoice creation / gate exit / gate entry dates.")
NEW_DIMS = [("GATE_PASS", "gate_pass", "Gate pass no"), ("GATE_EXIT", "gate_exit_no", "Gate exit no"),
            ("GATE_ENTRY", "gate_entry", "Gate entry no"), ("GATE_ENTRY_TXT", "gate_entry_date", "Gate entry date"),
            ("HU_DATE_TXT", "hu_date", "HU creation date"),
            ("GATE_PASS_TXT", "gate_pass_date", "Gate pass date")]
DL = {"key": "dl_hu_docs", "label": "HU documents - all rows (CSV)", "agg": "max", "col": "DL_HU_DOCS_URL",
      "format": "link", "time_agg": "last"}
PAGE = "p5"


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
    ds["dimensions"] += [{"col": c, "key": k, "type": "text", "group": "Gate docs", "label": l}
                         for c, k, l in NEW_DIMS if k not in dk]
    if DL["key"] not in {m["key"] for m in ds["measures"]}:
        ds["measures"].append(DL)
    body = {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", body))


def dashboard():
    rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
    json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DASH}_before_hu_docs.json"), "w"), indent=1)
    body = {k: rep[k] for k in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
    pages = [p for p in rep["definition"]["pages"] if p["id"] != PAGE]
    p2 = next(p for p in pages if p["id"] == "p2")
    top = min(v["y"] for v in p2["visuals"])
    head = [dict(v, id="d" + v["id"]) for v in p2["visuals"] if v["y"] == top]   # KPIs + last refreshed
    kpis = sorted([v for v in head if v["type"] == "kpi"], key=lambda v: v["x"])
    lr = next(v for v in head if "lastref" in v["id"])
    h = lr["h"]
    for i, k in enumerate(kpis):   # 4 KPIs x 2 + download 2 + last refreshed 2 = 12
        k.update(x=i * 2, w=2, y=top, h=h)
    lr.update(id=f"lastref_{PAGE}", x=len(kpis) * 2 + 2, y=top, w=2)
    dl = {"id": "dl_p5", "type": "table", "title": "Bulk download", "dims": [], "measures": [DL["key"]],
          "totals": False, "x": len(kpis) * 2, "y": top, "w": 2, "h": h}
    docs = {"id": "p5d1", "type": "table", "title": "HU wise - invoice, delivery, gate pass / exit / entry, dates",
            # 29-10 later: + plant from / to, gate pass / exit / entry dates
            "dims": ["hu", "sending", "recv_code", "invoice", "delivery", "gate_pass", "gate_pass_date", "gate_exit_no",
                     "gate_exit", "gate_entry", "gate_entry_date", "hu_date", "pgi_date", "inv_date"],
            "measures": ["qty", "value"], "x": 0, "y": top + h, "w": 12, "h": 14, "limit": 5000,
            "sort": {"by": "value", "dir": "desc"}}
    pages.append({"id": PAGE, "name": "HU Documents", "slicers": p2["slicers"], "visuals": kpis + [dl, lr, docs]})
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
        q = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100)}
        if v.get("sort"):
            q["sort"] = v["sort"]
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
        print(v["id"], r.status_code, r.text[:400])
    r = pulse.s.get(pulse.B + f"/api/v1/masters/{MASTER[0]}/export?sort=AGING_DAYS&dir=desc")
    print("export", r.status_code, r.headers.get("content-type"), len(r.content), "bytes,", r.text.count("\n"), "lines")


if __name__ == "__main__":
    master()
    dataset()
    b = dashboard()
    folder_link()
    test(b)
