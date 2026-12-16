"""End to end through the HTTP API: sign-in, CSRF, permissions, portals, report library, logs."""
from conftest import login

from pulse import db
from pulse.audit import access_log


def _actions(action, actor=None):
    with db.tx() as cur:
        cur.execute("select * from audit.event where action = %s and (%s::text is null or actor_emp_code = %s) order by id",
                    (action, actor, actor))
        return cur.fetchall()


def test_signed_out_gets_401_problem(client):
    r = client.get("/api/v1/me")
    assert r.status_code == 401 and r.headers["content-type"].startswith("application/problem+json")
    assert r.json()["trace_id"]


def test_dev_login_and_me(client):
    login(client, "A0001")
    me = client.get("/api/v1/me").json()
    assert me["user"]["emp_code"] == "A0001" and me["scope"]["all"]
    assert {n["key"] for n in me["nav"]} >= {"home", "portals", "reports", "admin"}
    assert _actions("auth.login", "A0001")


def test_mutation_without_csrf_is_refused(client):
    login(client, "A0001")
    del client.headers["X-CSRF-Token"]
    pid = None
    r = client.put("/api/v1/me/prefs", json={"lang": "hi"})
    assert r.status_code == 403


def test_permission_denied_is_logged(client):
    login(client, "S0002")
    r = client.get("/api/v1/admin/users")
    assert r.status_code == 403
    denied = _actions("access.denied", "S0002")
    assert denied and denied[-1]["outcome"] == "denied"


def test_portal_directory_respects_audience_and_logs_opens(client):
    login(client, "S0002")
    codes = {p["code"] for p in client.get("/api/v1/portals").json()["data"]}
    assert "report-portal" in codes and "snowsight" not in codes        # snowsight is PLATFORM/admin only
    pid = next(p["id"] for p in client.get("/api/v1/portals").json()["data"] if p["code"] == "report-portal")
    r = client.post("/api/v1/portals/%s/open" % pid)
    assert r.status_code == 200 and r.json()["url"].endswith(":8874")
    assert _actions("portal.open", "S0002")
    srm = next(p for p in client.get("/api/v1/portals").json()["data"] if p["code"] == "srm")
    assert srm["url"] is None and client.post("/api/v1/portals/%s/open" % srm["id"]).status_code == 409


def test_admin_can_add_portal_and_change_is_audited(client):
    login(client, "A0001")
    body = {"code": "test-portal", "name": "Test portal", "category": "Systems & APIs", "url": "http://127.0.0.1:9/x"}
    assert client.post("/api/v1/admin/portals", json=body).status_code == 200
    assert client.post("/api/v1/admin/portals", json=body).status_code == 409
    assert _actions("portal.create", "A0001")[-1]["object_id"] == "test-portal"
    bad = {**body, "code": "bad-url", "url": "javascript:alert(1)"}
    assert client.post("/api/v1/admin/portals", json=bad).status_code == 422


def test_store_directory_is_scoped_through_api(client):
    from test_security import _fill_store_directory
    _fill_store_directory()
    login(client, "S0002")
    assert [r["store_code"] for r in client.get("/api/v1/org/stores").json()["data"]] == ["S2"]
    login(client, "C0001")
    assert {r["store_code"] for r in client.get("/api/v1/org/stores").json()["data"]} == {"S1", "S2"}


def test_report_tree_edit_rights(client):
    login(client, "H0001")      # HR role: can view; cannot edit trees
    trees = {t["tree"]: t for t in client.get("/api/v1/reports/trees").json()["data"]}
    assert "central" in trees and "dept:HR" in trees and "dept:FINANCE" not in trees
    assert not trees["central"]["can_edit"]
    r = client.post("/api/v1/reports/folders", json={"tree": "central", "name": "Nope"})
    assert r.status_code == 403


def test_folder_create_move_and_cycle_guard(client):
    login(client, "A0001")
    a = client.post("/api/v1/reports/folders", json={"tree": "central", "name": "Sales"}).json()["data"]["id"]
    b = client.post("/api/v1/reports/folders", json={"tree": "central", "name": "Daily", "parent_id": a}).json()["data"]["id"]
    assert client.post("/api/v1/reports/folders", json={"tree": "central", "name": "sales"}).status_code == 409
    assert client.post("/api/v1/reports/folders/%s/move" % a, json={"parent_id": b}).status_code == 409   # into own child
    c = client.post("/api/v1/reports/folders", json={"tree": "central", "name": "Archive"}).json()["data"]["id"]
    assert client.post("/api/v1/reports/folders/%s/move" % b, json={"parent_id": c}).status_code == 200
    t = client.get("/api/v1/reports/tree?tree=central").json()["data"]
    assert next(f for f in t["folders"] if f["id"] == b)["parent_id"] == c
    assert _actions("reports.folder.move", "A0001")


def test_paste_design_preview_then_apply(client):
    login(client, "A0001")
    text = "Stock\n  Daily\n    Stores | report:store-hierarchy\n    Wiki | https://intranet.example/x\n  Monthly\n"
    p = client.post("/api/v1/reports/import/preview", json={"tree": "central", "mode": "merge", "text": text}).json()["data"]
    assert p["counts"] == {"new_folders": 3, "existing_folders": 0, "items": 2, "errors": 0}
    bad = client.post("/api/v1/reports/import/preview",
                      json={"tree": "central", "mode": "merge", "text": "X\n  Y | report:nope\n"}).json()["data"]
    assert bad["counts"]["errors"] == 1
    assert client.post("/api/v1/reports/import/apply",
                       json={"tree": "central", "mode": "merge", "text": "X\n  Y | report:nope\n"}).status_code == 422
    r = client.post("/api/v1/reports/import/apply", json={"tree": "central", "mode": "merge", "text": text})
    assert r.status_code == 200
    again = client.post("/api/v1/reports/import/preview", json={"tree": "central", "mode": "merge", "text": text}).json()["data"]
    assert again["counts"]["existing_folders"] == 3 and again["counts"]["new_folders"] == 0
    assert _actions("reports.import", "A0001")


def test_every_api_call_and_page_view_lands_in_access_log(client):
    login(client, "A0001")
    client.get("/api/v1/portals")
    r = client.post("/api/v1/log/view", json={"path": "/portals", "title": "Portals",
                                              "csrf": client.cookies.get("pulse_csrf")})
    assert r.status_code == 200
    access_log.flush()
    with db.tx() as cur:
        cur.execute("select kind, path, status from audit.access where actor_emp_code = 'A0001' order by id")
        rows = cur.fetchall()
    assert {"kind": "api", "path": "/api/v1/portals", "status": 200} in rows
    assert {"kind": "page", "path": "/portals", "status": 200} in rows
    logs = client.get("/api/v1/admin/logs/access", params={"actor": "A0001", "kind": "page"}).json()["data"]
    assert logs and logs[0]["path"] == "/portals"
    csv = client.get("/api/v1/admin/logs/actions", params={"actor": "A0001", "format": "csv"})
    assert csv.status_code == 200 and csv.text.startswith("id,ts,actor_emp_code")
    assert _actions("admin.logs.export", "A0001")


def test_logout_revokes_session(client):
    login(client, "A0001")
    assert client.post("/auth/logout").status_code == 200
    assert client.get("/api/v1/me").status_code == 401


def test_positional_reorder_renumbers_siblings(client):
    login(client, "A0001")
    ids = [client.post("/api/v1/reports/folders", json={"tree": "dept:HR", "name": n}).json()["data"]["id"]
           for n in ("One", "Two", "Three")]
    assert client.post("/api/v1/reports/folders/%s/move" % ids[2], json={"parent_id": None, "sort_order": 0}).status_code == 200
    t = client.get("/api/v1/reports/tree?tree=dept:HR").json()["data"]
    order = [f["name"] for f in sorted((f for f in t["folders"] if f["parent_id"] is None), key=lambda f: f["sort_order"])]
    assert order[:3] == ["Three", "One", "Two"]


def test_folder_order_exact_and_kept_over_restart(client):
    """Ties keep the shown (name) order, before_id places exactly, and the start-up seeds do not undo a person's order."""
    from pulse import db, seed
    login(client, "A0001")
    top = client.post("/api/v1/reports/folders", json={"tree": "dept:HR", "name": "Order test"}).json()["data"]["id"]
    ids = {n: client.post("/api/v1/reports/folders", json={"tree": "dept:HR", "name": n, "parent_id": top}).json()["data"]["id"]
           for n in ("D", "B", "C", "A")}
    with db.tx() as cur:
        cur.execute("update nav.folder set sort_order = 10 where parent_id = %s", (top,))

    def names(parent):
        fs = client.get("/api/v1/reports/tree?tree=dept:HR").json()["data"]["folders"]
        return [f["name"] for f in sorted((f for f in fs if f["parent_id"] == parent), key=lambda f: (f["sort_order"], f["name"]))]
    url = "/api/v1/reports/folders/%s/move"
    assert client.post(url % ids["D"], json={"parent_id": top, "before_id": ids["B"]}).status_code == 200
    assert names(top) == ["A", "D", "B", "C"]
    assert client.post(url % ids["D"], json={"parent_id": top, "before_id": top}).status_code == 409   # not a sibling
    # a folder a seed lays out from code: Retail Operations' top level (ro_layout)
    with db.tx() as cur:
        cur.execute("select id, name from nav.folder where tree = 'dept:RETAIL_OPS' and section = 'reports' and parent_id is null"
                    " and not is_archived order by sort_order, lower(name)")
        rs = cur.fetchall()
    assert len(rs) > 2
    first, last = str(rs[0]["id"]), str(rs[-1]["id"])
    assert client.post(url % last, json={"parent_id": None, "before_id": first}).status_code == 200
    with db.tx() as cur:
        seed.run(cur)
        cur.execute("select id from nav.folder where tree = 'dept:RETAIL_OPS' and section = 'reports' and parent_id is null"
                    " and not is_archived order by sort_order, lower(name)")
        after = [str(r["id"]) for r in cur.fetchall()]
    assert after == [last] + [str(r["id"]) for r in rs[:-1]]
    assert names(top) == ["A", "D", "B", "C"]
