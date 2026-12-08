"""Local test server for the CEO Cockpit: the staged pulse/modules/ceo_cockpit.py and pulse/ceo/* served by FastAPI,
with Pulse's db / gateway / auth replaced by stubs; gateway.run_sql runs the module's SQL on Snowflake through sfconn.
Usage: python harness.py [port]   (then open http://<LAN IP>:<port>/ceo/cockpit)"""
import contextlib
import importlib.util
import sys
import types
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, r"C:\Users\nikhil.chhokra\snowflake-ops")
import sfconn  # noqa: E402

STAGE = Path(__file__).resolve().parents[1] / "v2pulse-staging" / "pulse"
CONN = None
FUNDS = []


def _j(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat(sep=" ") if isinstance(v, datetime) else v.isoformat()
    return v


class GatewayError(Exception):
    status = 502


def run_sql(code, sql, binds, key_parts, user_id, cache_seconds=300, max_rows=50000, bucket="t2", limit=0, executor=None):
    global CONN
    if CONN is None:
        CONN = sfconn.connect(warehouse="COMPUTE_WH", database="V2RETAIL")
    cur = CONN.cursor()
    cur.execute(sql, binds)
    cols = [d[0] for d in cur.description]
    rows = cur.fetchmany(max_rows)
    print(code, len(rows), "rows")
    return {"columns": cols, "rows": [[_j(v) for v in r] for r in rows], "as_of": datetime.now().isoformat()}


class Cur:
    def __init__(self):
        self._r = None

    def execute(self, sql, args=()):
        s = sql.lower()
        if s.startswith("select") and "ceo_fund_outlook" in s:
            kind, start = args
            hits = [f for f in FUNDS if f["kind"] == kind and f["period_start"] == start]
            self._r = hits[-1] if hits else None
        elif s.startswith("insert into ops.ceo_fund_outlook"):
            kind, start, amt, note, by = args
            FUNDS.append({"id": len(FUNDS) + 1, "kind": kind, "period_start": start, "amount_cr": amt, "note": note,
                          "entered_by": by, "entered_at": datetime.now()})
            self._r = {"id": len(FUNDS)}

    def fetchone(self):
        return self._r


@contextlib.contextmanager
def tx():
    yield Cur()


class Ctx:
    user_id = "test"
    emp_code = "TEST01"

    def can(self, p):
        return True


def require(*perms):
    def dep():
        return Ctx()
    return dep


pulse = types.ModuleType("pulse"); pulse.__path__ = []
data = types.ModuleType("pulse.data"); data.__path__ = []
gw = types.ModuleType("pulse.data.gateway"); gw.run_sql = run_sql; gw.GatewayError = GatewayError
iam = types.ModuleType("pulse.iam"); iam.__path__ = []
ctxm = types.ModuleType("pulse.iam.context"); ctxm.Ctx = Ctx
web = types.ModuleType("pulse.web"); web.require = require
db = types.ModuleType("pulse.db"); db.tx = tx
audit = types.ModuleType("pulse.audit"); audit.action = lambda *a, **k: print("audit", a[2], a[5] if len(a) > 5 else k)
modules = types.ModuleType("pulse.modules"); modules.__path__ = []
pulse.data, pulse.iam, pulse.web, pulse.db, pulse.audit, data.gateway, iam.context = data, iam, web, db, audit, gw, ctxm
for m in (pulse, data, gw, iam, ctxm, web, db, audit, modules):
    sys.modules[m.__name__] = m
spec = importlib.util.spec_from_file_location("pulse.modules.ceo_cockpit", STAGE / "modules" / "ceo_cockpit.py")
ceo = importlib.util.module_from_spec(spec); sys.modules[spec.name] = ceo; spec.loader.exec_module(ceo)

from fastapi import FastAPI  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402

app = FastAPI()
app.include_router(ceo.router)


@app.get("/ceo/cockpit")
def page():
    return FileResponse(STAGE / "ceo" / "cockpit.html")


@app.get("/ceo/cockpit.js")
def js():
    return FileResponse(STAGE / "ceo" / "cockpit.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(sys.argv[1]) if len(sys.argv) > 1 else 8899)
