"""BM ROUTING MASTER as a native V2Pulse dashboard (user 2026-11-06: "deploy on portal", chose native dashboard).
BI dataset bm_routing_master over PULSE.V_MST_BM_ROUTING_MASTER (master bm-routing-master) + 1-page dashboard
(full-width table, all 34 rows) + link in the folder that already holds the master.
Run:  python register_bm_routing_pulse.py   (asks V2 Parivar password; PE defaults to V23375)"""
import getpass, json, os, sys
os.environ.setdefault("PE", "V23375")
if not os.environ.get("PP"):
    os.environ["PP"] = getpass.getpass("V2 Parivar password: ")
import pulse

HERE = os.path.dirname(os.path.abspath(__file__))
DS, MASTER, SRC = "bm_routing_master", "bm-routing-master", "V2RETAIL.PULSE.V_MST_BM_ROUTING_MASTER"
LINK_CODE = "BM_ROUTING_MASTER_DASHBOARD"
NOTE = "B&M T&A PO routing steps: SEQ, LOB, DEPT, SUB DEPT, routing type, macro and micro routing (34 steps)."
COLS = [("SEQ", "seq", "SEQ"), ("LOB", "lob", "LOB"), ("DEPT", "dept", "DEPT"), ("SUB_DEPT", "sub_dept", "SUB DEPT"),
        ("ROUTING_TYPE", "routing_type", "ROUTING TYPE"), ("MACRO_ROUTING", "macro_routing", "MACRO ROUTING"),
        ("MICRO_ROUTING", "micro_routing", "MICRO ROUTING")]
DIMS = [k for _, k, _ in COLS]


def find_master_folder():
    trees = pulse.call("GET", "/api/v1/reports/trees")
    trees = trees.get("data", trees)
    for t in trees:
        tid = t.get("tree") or t.get("code") or t.get("id")
        d = pulse.s.get(pulse.B + "/api/v1/reports/tree", params={"tree": tid}).json().get("data", {})
        for it in d.get("items", []):
            if MASTER in json.dumps(it):
                return tid, it.get("folder_id"), d
    return None, None, None


def dataset():
    dims = [{"col": c, "key": k, "type": "text", "group": "Routing", "label": l} for c, k, l in COLS]
    meas = [{"key": "steps", "label": "Steps", "agg": "count", "col": "SEQ", "format": "num", "time_agg": "sum"}]
    ds = {"code": DS, "name": "APPAREL ROUTING MASTER", "description": NOTE, "source_object": SRC, "dimensions": dims,
          "measures": meas, "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [],
          "cache_seconds": 900, "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def pick_sort():
    for s in ({"by": "seq", "dir": "asc"}, None):
        body = {"dataset": DS, "dims": DIMS, "measures": ["steps"], "limit": 500}
        if s: body["sort"] = s
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=body)
        print("query sort", s, r.status_code, r.text[:300])
        if r.status_code == 200:
            return s
    sys.exit("bi/query failed")


def dashboard(sort):
    t = {"id": "t1", "type": "table", "title": "APPAREL ROUTING MASTER", "dims": DIMS, "measures": ["steps"],
         "totals": False, "x": 0, "y": 0, "w": 12, "h": 14, "limit": 500}
    if sort: t["sort"] = sort
    pages = [{"id": "p1", "name": "Routing Master",
              "slicers": [{"dim": "routing_type"}, {"dim": "macro_routing"}], "visuals": [t]}]
    rep = {"name": "APPAREL ROUTING MASTER", "category": "Sourcing", "visibility": "library", "status": "published",
           "dataset": DS, "audience_roles": [], "description": NOTE, "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_bm_routing_dash.json")
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        print(pulse.call("PUT", f"/api/v1/bi/reports/{did}", rep))
        return did
    r = pulse.call("POST", "/api/v1/bi/reports", rep); print(r)
    did = (r.get("data") or r)["id"]
    json.dump({"id": did}, open(f, "w"))
    return did


def folder(did, tree, fid, d):
    if not fid:
        print("master not found in any report folder -> dashboard is in BI library only; link not added")
        return
    body = {"code": LINK_CODE, "name": "APPAREL ROUTING MASTER (dashboard)", "description": NOTE, "layer": "department" if str(tree).startswith("dept:") else "central",
            "owner_dept": str(tree)[5:] if str(tree).startswith("dept:") else None, "kind": "link", "url": f"{pulse.B}/reports/dynamic/{did}", "status": "live",
            "audience_roles": [], "tags": ["bm", "routing", "master"]}
    print(pulse.call("POST", "/api/v1/admin/reports", body))
    have = json.dumps([i for i in d.get("items", []) if i.get("folder_id") == fid])
    if LINK_CODE not in have:
        print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": LINK_CODE}))
    print("folder", tree, fid)


if __name__ == "__main__":
    # master is not in any report folder (masters live under /masters); link goes to SOURCING > T&A
    tree, fid = "dept:SOURCING", "c8f31049-fb04-4b20-bdde-44ca9713b046"
    d = pulse.s.get(pulse.B + "/api/v1/reports/tree", params={"tree": tree}).json()["data"]
    dataset()
    did = dashboard(pick_sort())
    folder(did, tree, fid, d)
    print("DASHBOARD URL:", f"{pulse.B}/reports/dynamic/{did}")
