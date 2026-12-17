"""V2Pulse: show 'Last refreshed' on every warehouse (wm_*) dashboard and master. Needs the PULSE views to carry
LAST_REFRESHED (add_last_refreshed_views.py). Re-runnable. Run with env PE / PP."""
import pulse

DIM = {"col": "LAST_REFRESHED", "key": "last_refreshed", "type": "text", "group": "Refresh", "label": "Last refreshed"}
DS_KEYS = ["code", "name", "description", "source_object", "dimensions", "measures", "snapshot_dim", "scope_column",
           "status", "audience_roles", "cache_seconds", "refresh_note"]
REP_KEYS = ["name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition"]
MASTER_DROP = {"id", "row_count", "profiled_at", "updated_at", "scoped", "column_count"}


def datasets():
    out = {}
    for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"]:
        if not d["code"].startswith("wm_"):
            continue
        if not any(x["key"] == DIM["key"] for x in d["dimensions"]):
            d["dimensions"].append(dict(DIM))
            r = pulse.call("PUT", f"/api/v1/admin/bi/datasets/{d['code']}", {k: d.get(k) for k in DS_KEYS})
            print("  dataset", d["code"], r)
        out[d["code"]] = d["measures"][0]["key"]
    return out


def dashboards(first_measure):
    reps = pulse.call("GET", "/api/v1/bi/reports")["data"]
    for rep in reps:
        if rep.get("dataset") not in first_measure:
            continue
        full = pulse.call("GET", f"/api/v1/bi/reports/{rep['id']}")
        full = full.get("data") or full
        changed = False
        for p in full["definition"]["pages"]:
            if any(v["id"].startswith("lastref") for v in p["visuals"]):
                continue
            for v in p["visuals"]:
                v["y"] = v.get("y", 0) + 2
            p["visuals"].insert(0, {"id": f"lastref_{p['id']}", "type": "table", "title": "Last refreshed",
                                    "dims": ["last_refreshed"], "measures": [first_measure[rep["dataset"]]],
                                    "x": 0, "y": 0, "w": 12, "h": 2, "limit": 1,
                                    "sort": {"by": "last_refreshed", "dir": "desc"}})
            changed = True
        if changed:
            r = pulse.call("PUT", f"/api/v1/bi/reports/{rep['id']}", {k: full.get(k) for k in REP_KEYS})
            print("  dashboard", rep["name"], r)
        q = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": rep["dataset"], "dims": ["last_refreshed"],
                                                             "measures": [first_measure[rep["dataset"]]], "limit": 5})
        rows = q.json().get("data", {}).get("rows") if q.status_code == 200 else q.text[:200]
        print(f"TEST {rep['name']:32} {q.status_code} {rows}")


def masters():
    for m in pulse.call("GET", "/api/v1/admin/masters")["data"]:
        if not m["code"].startswith("wm-"):
            continue
        if any(c["name"] == "LAST_REFRESHED" for c in m.get("columns") or []):
            print(f"TEST master {m['code']:28} already has LAST_REFRESHED"); continue
        pr = pulse.s.post(pulse.B + f"/api/v1/admin/masters/{m['code']}/profile")
        if pr.status_code != 200:
            print(f"FAIL master {m['code']:28} profile {pr.status_code} {pr.text[:200]}"); continue
        cols = pulse.call("GET", f"/api/v1/masters/{m['code']}")["data"]["columns"]
        body = {k: v for k, v in m.items() if k not in MASTER_DROP}
        body["columns"] = cols
        r = pulse.s.put(pulse.B + f"/api/v1/admin/masters/{m['code']}", json=body)
        rows = pulse.s.get(pulse.B + f"/api/v1/masters/{m['code']}/rows?limit=1")
        lr = (rows.json().get("data") or [{}])[0].get("LAST_REFRESHED") if rows.status_code == 200 else rows.text[:150]
        print(f"TEST master {m['code']:28} put {r.status_code} rows {rows.status_code} LAST_REFRESHED={lr}")


if __name__ == "__main__":
    fm = datasets()
    dashboards(fm)
    masters()
