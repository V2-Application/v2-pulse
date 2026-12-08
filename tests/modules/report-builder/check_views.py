from fastapi.testclient import TestClient
import pulse.app as a
from pulse import web, db
from pulse.iam.context import Ctx

def ctx(code, perms, roles=("EXEC",)):
    return Ctx(user_id=None, emp_code=code, display_name=code, session_id=None, provider="test", roles=list(roles),
               permissions=set(perms), scope=db.Scope(all=True, sites=[]) if hasattr(db, "Scope") else None)

from pulse import seed
with db.tx() as cur:
    seed.run(cur)
with db.tx() as cur:
    cur.execute("select code, status, audience_roles from bi.dataset order by code limit 3")
    print("datasets:", cur.fetchall())
who = {"u": ctx("V1", {"reports.view", "reports.personal"})}
a.app.dependency_overrides[web.current] = lambda: who["u"]
H = {"X-CSRF-Token": "t"}
c = TestClient(a.app, base_url="http://192.168.151.27:8875", client=("192.168.149.227", 50000), cookies={"pulse_csrf": "t"})
with db.tx() as cur:
    cur.execute("select code from bi.dataset where status = 'live' and (audience_roles is null or audience_roles = '{}') limit 1")
    ds = "alc_gap"
body = {"name": "Zone sales", "dept": "retail", "dataset": ds, "grid": "report", "definition": {"items": ["f:sale_v"]}}
r = c.post("/api/v1/rbuilder/views", json=body, headers=H); print("create", r.status_code, r.json().get("data", r.json()).get("id") if r.status_code == 200 else r.text[:200])
vid = r.json()["data"]["id"]
r = c.post("/api/v1/rbuilder/views", json=dict(body, is_shared=True), headers=H); print("share w/o design", r.status_code)
r = c.post("/api/v1/rbuilder/views", json=dict(body, dataset="nope"), headers=H); print("bad dataset", r.status_code)
r = c.get("/api/v1/rbuilder/views"); print("list", r.status_code, [v["name"] for v in r.json()["data"]], r.json()["can_save"], r.json()["can_share"])
who["u"] = ctx("V2", {"reports.view", "reports.personal"})
r = c.get("/api/v1/rbuilder/views"); print("other user sees", [v["name"] for v in r.json()["data"]])
r = c.put(f"/api/v1/rbuilder/views/{vid}", json=dict(body, name="hijack"), headers=H); print("other user update", r.status_code)
r = c.delete(f"/api/v1/rbuilder/views/{vid}", headers=H); print("other user delete", r.status_code)
who["u"] = ctx("V3", {"reports.view", "reports.personal", "reports.design"})
r = c.post("/api/v1/rbuilder/views", json=dict(body, name="Shared one", is_shared=True), headers=H); print("designer share", r.status_code)
who["u"] = ctx("V2", {"reports.view"})
r = c.get("/api/v1/rbuilder/views"); print("viewer sees", [v["name"] for v in r.json()["data"]], "can_save", r.json()["can_save"])
r = c.post("/api/v1/rbuilder/views", json=body, headers=H); print("viewer save", r.status_code)
who["u"] = ctx("V1", {"reports.view", "reports.personal"})
r = c.put(f"/api/v1/rbuilder/views/{vid}", json=dict(body, name="Zone sales v2"), headers=H); print("owner update", r.status_code, r.json()["data"]["name"])
r = c.delete(f"/api/v1/rbuilder/views/{vid}", headers=H); print("owner delete", r.status_code)
r = c.get("/api/v1/rbuilder/views"); print("after delete", [v["name"] for v in r.json()["data"]])
with db.tx() as cur:
    cur.execute("select action, object_id from audit.event where action like 'rbuilder.%' order by id"); print("audit", [tuple(x.values()) for x in cur.fetchall()])
who["u"] = ctx("V9", {"reports.view"}, roles=("STORE_STAFF",))
r = c.get("/api/v1/rbuilder/views"); print("outside audience sees", [v["name"] for v in r.json()["data"]])
