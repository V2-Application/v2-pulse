"""Month filter on the Summary page of the HUB OPS dashboards (user 2026-10-16: "in dashboard summary add the month
filter also"). HUB PRD already has grc_month. Each dataset gets a date dim with grain month on a real DATE column of its
PULSE view; the slicer goes first on the Summary page. Re-runnable. Run with env PE / PP."""
import pulse

# dashboard id: (dataset, dim key, DATE column, label)
TARGETS = {
    "00f32aa6-f280-4931-b44a-ababcff6e19f": ("wm_hub_grc", "scan_month", "SCAN_DATE_D", "Scan month"),
    "485e3690-62b1-446b-b603-ded9970afd63": ("wm_hub_intransit", "pgi_month", "PGI_DATE", "PGI month"),
    "545296f1": ("wm_hub_dispatch", "exit_month", "GATE_EXIT_DATE", "Gate exit month"),
}


def full_id(prefix):
    if len(prefix) == 36:
        return prefix
    lib = pulse.s.get(pulse.B + "/api/v1/bi/reports?scope=library").json()["data"]
    return next(r["id"] for r in lib if r["id"].startswith(prefix))


def main():
    admin = {d["code"]: d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"]}
    for did, (code, key, col, label) in TARGETS.items():
        did = full_id(did)
        ds = admin[code]
        if not any(d["key"] == key for d in ds["dimensions"]):
            ds["dimensions"].append({"col": col, "key": key, "type": "date", "grain": "month", "group": "Dates",
                                     "label": label})
            body = {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}
            r = pulse.s.put(pulse.B + f"/api/v1/admin/bi/datasets/{code}", json=body)
            print(code, "dim", key, r.status_code, r.text[:150])
        rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{did}").json()["data"]
        page = next(p for p in rep["definition"]["pages"] if p["name"].lower() == "summary")
        if not any(s["dim"] == key for s in page["slicers"]):
            page["slicers"].insert(0, {"dim": key})
            body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles",
                                        "description")}
            body["definition"] = rep["definition"]
            r = pulse.s.put(pulse.B + f"/api/v1/bi/reports/{did}", json=body)
            print(rep["name"], "slicer", r.status_code, r.text[:150])
        q = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": code, "dims": [key],
                                                               "measures": [ds["measures"][0]["key"]], "limit": 24})
        print(code, key, q.status_code, q.json()["data"]["rows"] if q.status_code == 200 else q.text[:200])


if __name__ == "__main__":
    main()
