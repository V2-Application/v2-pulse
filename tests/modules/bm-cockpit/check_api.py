"""In-process check of the B&M Head Cockpit API on live Snowflake + a throwaway Postgres. Saves the cockpit and a few drill
responses to tests/out/ for the page render check (render_check.js)."""
import json
import pathlib
import sys
from datetime import date, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import harness  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

OUT = pathlib.Path(__file__).parent / "out"
OUT.mkdir(exist_ok=True)
harness._pg_start()
c = TestClient(harness.app)
try:
    r = c.get("/api/v1/bm/cockpit")
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    (OUT / "cockpit.json").write_text(json.dumps(r.json()), encoding="utf-8")
    print("as_of", d["as_of"], "built", d["built_at"], "kpis", len(d["kpis"]), "runs", d["runs"], "actions", d["actions"])
    assert len(d["kpis"]) == 13
    for k in d["kpis"]:
        co = k["co"]
        assert co and co["rag"] in "RAG", k["kpi"]
        assert k["divs"], k["kpi"]
        sa = sum(x["act"] or 0 for x in k["divs"])
        assert abs(sa - co["act"]) <= 1e-6 * max(1, abs(co["act"])), (k["kpi"], sa, co["act"])
        print(f"  {k['block']:6} {k['kpi']:12} {co['val']:8.1f} {co['rag']}  divs {len(k['divs']):2}  MJ R/A/G {co['nr']}/{co['na']}/{co['ng']}  data {co['data_dt']}")

    # drill: division -> category -> item, and each level ties to its parent
    for kpi in ("STK_VS_PR", "SALE_ACH", "PO_RED", "VND_OTD", "AGED_180", "TNA_GAP", "OTB_UTIL"):
        dv = c.get("/api/v1/bm/cockpit/drill", params={"kpi": kpi, "lvl": "DIV"}).json()["data"]["rows"]
        top = max(dv, key=lambda x: x["tgt"] or 0)
        mj = c.get("/api/v1/bm/cockpit/drill", params={"kpi": kpi, "lvl": "MJ", "div": top["code"]}).json()["data"]["rows"]
        assert mj and all(x["div"] == top["code"] for x in mj)
        s = sum(x["act"] or 0 for x in mj)
        assert abs(s - top["act"]) <= 1e-6 * max(1, abs(top["act"])), (kpi, s, top["act"])
        assert top["nr"] == sum(1 for x in mj if x["rag"] == "R"), (kpi, top["nr"])
        line = f"drill {kpi:9} DIV {len(dv):2} -> {top['code']} MJ {len(mj):3} (ties)"
        if kpi in ("PO_RED", "VND_OTD", "AGED_180", "TNA_GAP"):
            m0 = next(x for x in mj if x["rag"] in ("R", "A"))
            it = c.get("/api/v1/bm/cockpit/drill", params={"kpi": kpi, "lvl": "ITEM", "div": top["code"], "mj": m0["code"]}).json()["data"]
            assert it["rows"] and all(x["mj"] == m0["code"] for x in it["rows"]), kpi
            line += f" -> {m0['code']} ITEM {len(it['rows'])}; first {it['rows'][0]['code']} {it['rows'][0]['name']}"
            (OUT / f"drill_{kpi}_item.json").write_text(json.dumps(it), encoding="utf-8")
        print(line)
    allpo = c.get("/api/v1/bm/cockpit/drill", params={"kpi": "PO_RED", "lvl": "ITEM", "div": "KIDS"}).json()["data"]["rows"]
    print("PO_RED items in KIDS:", len(allpo))

    # bad input
    for p in ({"kpi": "X", "lvl": "DIV"}, {"kpi": "PO_RED", "lvl": "Z"}, {"kpi": "PO_RED", "lvl": "MJ", "div": "a';drop"}):
        assert c.get("/api/v1/bm/cockpit/drill", params=p).status_code == 422, p

    # owners
    o = c.get("/api/v1/bm/owners", params={"q": "ash"}).json()["data"]
    assert [x["emp_code"] for x in o] == ["V10001"], o
    assert c.get("/api/v1/bm/owners", params={"q": "left"}).json()["data"] == []
    assert c.get("/api/v1/bm/owners", params={"q": "a"}).status_code == 422

    # action lifecycle on a Red PO
    po = allpo[0]
    body = {"kpi": "PO_RED", "lvl": "ITEM", "code": po["code"], "name": po["name"], "div": po["div"], "mj": po["mj"], "rag": po["rag"],
            "val": po["val"], "as_of": d["as_of"], "owner_code": "v10002", "due_date": (date.today() + timedelta(days=5)).isoformat(),
            "note": "Chase vendor for dispatch date"}
    r = c.post("/api/v1/bm/actions", json=body)
    assert r.status_code == 200, r.text
    a = r.json()["data"]
    assert a["owner_code"] == "V10002" and a["owner_name"] == "RAVI KUMAR" and a["status"] == "open" and not a["overdue"]
    assert c.post("/api/v1/bm/actions", json={**body, "owner_code": "V10003"}).status_code == 422          # left employee
    assert c.post("/api/v1/bm/actions", json={**body, "due_date": "2026-01-01"}).status_code == 422        # past due date
    assert c.post("/api/v1/bm/actions", json={**body, "kpi": "NOPE"}).status_code == 422
    rows = c.get("/api/v1/bm/cockpit/drill", params={"kpi": "PO_RED", "lvl": "ITEM", "div": po["div"], "mj": po["mj"]}).json()["data"]["rows"]
    hit = next(x for x in rows if x["code"] == po["code"])
    assert hit["action"] and hit["action"]["owner_name"] == "RAVI KUMAR", hit
    # a division-level action
    dv = next(x for x in d["kpis"] if x["kpi"] == "TNA_GAP")["divs"][0]
    r2 = c.post("/api/v1/bm/actions", json={"kpi": "TNA_GAP", "lvl": "DIV", "code": dv["code"], "name": dv["name"], "div": dv["code"], "rag": dv["rag"],
                                            "val": dv["val"], "owner_code": "V10001", "due_date": date.today().isoformat(), "note": "Clear city-status overdue"})
    assert r2.status_code == 200, r2.text
    dvr = c.get("/api/v1/bm/cockpit/drill", params={"kpi": "TNA_GAP", "lvl": "DIV"}).json()["data"]["rows"]
    assert next(x for x in dvr if x["code"] == dv["code"])["action"]["owner_code"] == "V10001"
    cnt = c.get("/api/v1/bm/cockpit").json()["data"]["actions"]
    assert cnt["open"] == 2 and cnt["by_kpi"]["PO_RED"]["open"] == 1, cnt
    # update: reassign + move due, then close
    r = c.put(f"/api/v1/bm/actions/{a['id']}", json={"owner_code": "V10001", "due_date": (date.today() + timedelta(days=9)).isoformat(), "note": "Chase vendor; escalate"})
    assert r.status_code == 200 and r.json()["data"]["owner_code"] == "V10001", r.text
    r = c.put(f"/api/v1/bm/actions/{a['id']}", json={"status": "done", "note": "Dispatched 25-Nov"})
    assert r.json()["data"]["status"] == "done" and r.json()["data"]["close_note"] == "Dispatched 25-Nov", r.text
    log = c.get(f"/api/v1/bm/actions/{a['id']}/log").json()["data"]
    ev = [x["event"] for x in log]
    assert sorted(ev) == sorted(["created", "reassigned", "due_changed", "noted", "done"]), ev
    assert c.get("/api/v1/bm/actions", params={"status": "done"}).json()["data"][0]["id"] == a["id"]
    assert len(c.get("/api/v1/bm/actions", params={"status": "open"}).json()["data"]) == 1
    assert len(c.get("/api/v1/bm/actions", params={"status": "all", "mine": "true"}).json()["data"]) == 2
    r = c.put(f"/api/v1/bm/actions/{a['id']}", json={"status": "open"})
    assert r.json()["data"]["status"] == "open" and r.json()["data"]["closed_at"] is None and r.json()["data"]["close_note"] == ""
    assert c.put("/api/v1/bm/actions/999999", json={"status": "done"}).status_code == 404
    acts = c.get("/api/v1/bm/actions", params={"status": "all"}).json()
    (OUT / "actions.json").write_text(json.dumps(acts), encoding="utf-8")
    print("audit events:", [x[0] for x in harness.AUDIT])

    # permissions: a viewer cannot act
    harness.Ctx.perms = {"bm.cockpit.view"}
    assert c.post("/api/v1/bm/actions", json=body).status_code == 403
    assert c.get("/api/v1/bm/owners", params={"q": "ash"}).status_code == 403
    assert c.get("/api/v1/bm/cockpit").json()["data"]["can_act"] is False
    harness.Ctx.perms = set()
    assert c.get("/api/v1/bm/cockpit").status_code == 403
    print("ALL CHECKS PASSED")
finally:
    harness._pg_stop()
