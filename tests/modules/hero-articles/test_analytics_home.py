import os, sys, types, uuid
sys.path.insert(0, os.environ["PYLIB"]); sys.path.insert(0, os.getcwd())
from pulse import db, seed
from pulse.iam.context import Ctx
from pulse.db import Scope
from pulse.iam import roles
from pulse.modules import analytics, hero_catalog as hc, home
import pulse.app as app

with db.tx() as cur:
    cur.execute("select id::text, name from bi.report where id = %s", (hc.HOME_REPORT_ID,)); print("before:", cur.fetchone())
    seed.run(cur)
    cur.execute("select id::text, name, category from bi.report where id = %s", (hc.HOME_REPORT_ID,)); print("after:", cur.fetchone())
    cur.execute("select category, count(*) n from bi.report where visibility='library' group by 1 order by 1"); print(cur.fetchall())
    cur.execute("select code from bi.dataset where code like 'karma%%' order by 1"); print([r["code"] for r in cur.fetchall()])
    cur.execute("select code, permissions @> array['analytics.view'] has from iam.role where code in ('HR','STORE_STAFF','EXEC')"); print(cur.fetchall())
    uid = uuid.uuid4()
    cur.execute("insert into iam.users (id, emp_code, display_name, status) values (%s,'T9','Test User','active')", (uid,))
req = types.SimpleNamespace(state=types.SimpleNamespace(request_id="t", client_ip="127.0.0.1"), headers={}, url=types.SimpleNamespace(path="/t"))
def ctx(r):
    perms = set()
    for code in ["EMPLOYEE"] + r:
        perms.update(roles.ROLES[code][2])
    return Ctx(user_id=str(uid), emp_code="T9", display_name="Test User", session_id=None, provider="local", roles=["EMPLOYEE"] + r,
               permissions=perms, scope=Scope(all=True), scope_label="Company")
for r in (["EXEC"], ["HR"], ["STORE_MGR"]):
    out = analytics.catalog(req, ctx(r))
    print(r, [(g["title"], [d["name"] + " (%d pages)" % len(d["pages"]) for d in g["dashboards"]]) for g in out["data"]])
app.STATIC = os.environ["STATICDIR"]
html = app.spa("reports").body.decode()
print("injected:", html.count("/theme/overrides.css"), html.count("/theme/overrides.js"))
print("hub:", app.analytics_home().path.endswith("index.html"), app.analytics_js().media_type, app.theme_js().media_type)
print("me nav:", [n for n in home.NAV if n[0] == "analytics"])
print("ALL OK")
