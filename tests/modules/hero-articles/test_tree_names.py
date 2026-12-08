"""Tree names are data: defaults, rename, clash, permission, Hindi name, reset, masters, audit, the page routes."""
import os, sys, types, uuid
sys.path.insert(0, os.environ["PYLIB"]); sys.path.insert(0, os.getcwd())
from fastapi import HTTPException
from pulse import db, seed
from pulse.iam.context import Ctx
from pulse.db import Scope
from pulse.modules import reports, workspace
import pulse.app as app

with db.tx() as cur:
    seed.run(cur)
    uid = uuid.uuid4()
    cur.execute("insert into iam.users (id, emp_code, display_name, status) values (%s,'T1','Tester','active')", (uid,))
    cur.execute("select code, name from iam.org_node where node_type='dept' and is_active order by code limit 2")
    d1, d2 = cur.fetchall()

def ctx(perms, depts=()):
    return Ctx(user_id=str(uid), emp_code="T1", display_name="Tester", session_id=None, provider="local", roles=["X"],
               permissions=set(perms), scope=Scope(all=True), depts=list(depts))
req = types.SimpleNamespace(state=types.SimpleNamespace(request_id="t", client_ip="127.0.0.1"), headers={}, url=types.SimpleNamespace(path="/t"))
admin = ctx(["reports.view", "reports.tree.all", "masters.view", "masters.tree.all", "ct.view_all"])
viewer = ctx(["reports.view"])
deptown = ctx(["reports.view", "reports.tree.dept"], [d1["code"]])

def names(section="reports", c=admin):
    return {t["tree"]: t["name"] for t in reports._trees(c, section)["data"]}

def expect(code, fn):
    try:
        fn(); raise AssertionError("expected %s" % code)
    except HTTPException as e:
        assert e.status_code == code, (e.status_code, e.detail); return e.detail

N = reports.TreeNameIn
assert names()["central"] == "Central"                               # migration seeded the old name
reports._rename_tree("central", N(name="  Company reports "), admin, "reports", req)
assert names()["central"] == "Company reports"
assert names("masters")["central"] == "Central"                       # sections are independent
t1, t2 = "dept:" + d1["code"], "dept:" + d2["code"]
assert names()[t1] == d1["name"]                                      # department default
print("clash:", expect(409, lambda: reports._rename_tree(t1, N(name="company REPORTS"), admin, "reports", req)))
print("clash with dept default:", expect(409, lambda: reports._rename_tree("central", N(name=d2["name"]), admin, "reports", req)))
print("viewer:", expect(403, lambda: reports._rename_tree("central", N(name="X"), viewer, "reports", req)))
print("other dept:", expect(403, lambda: reports._rename_tree(t2, N(name="X"), deptown, "reports", req)))
print("central by dept owner:", expect(403, lambda: reports._rename_tree("central", N(name="X"), deptown, "reports", req)))
print("bad tree:", expect(422, lambda: reports._rename_tree("dept:x;drop", N(name="X"), admin, "reports", req)))
reports._rename_tree(t1, N(name="My dept reports", name_hi="मेरी रिपोर्ट"), deptown, "reports", req)
row = [t for t in reports._trees(admin, "reports")["data"] if t["tree"] == t1][0]
assert row["name"] == "My dept reports" and row["name_hi"] == "मेरी रिपोर्ट" and row["default_name"] == d1["name"], row
reports._rename_tree(t1, N(name=""), deptown, "reports", req)          # back to default
assert names()[t1] == d1["name"]
reports._rename_tree("central", N(name="Company masters"), admin, "masters", req)
with db.tx() as cur:
    assert reports.tree_name(cur, "masters") == "Company masters"
    cur.execute("select count(*) n from audit.event where action like '%%.tree.rename'")
    print("audit rows:", cur.fetchone()["n"])
assert app.manage_trees().path.endswith("trees.html") and app.manage_trees_js().media_type == "text/javascript"
print("ALL OK")
