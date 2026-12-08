"""In-process harness for the B&M Head Cockpit: the staged pulse/modules/bm_cockpit.py with Pulse's gateway / db / auth
replaced. gateway.run_sql runs on live Snowflake (sfconn); db.tx runs on a throwaway embedded Postgres (pgserver) with
migration 0024 and a minimal iam.users, so the action SQL is exercised for real.
Env: BM_PGDATA = data dir for the test Postgres (default: .dev under this folder)."""
import contextlib
import importlib.util
import os
import pathlib
import subprocess
import sys
import types
from datetime import date, datetime
from decimal import Decimal

import pgserver
import psycopg
from psycopg.rows import dict_row

sys.path.insert(0, r"C:\Users\nikhil.chhokra\snowflake-ops")
import sfconn  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
STAGE = HERE.parents[2]   # repo root (pulse/, db/)
PORT = 55433
BIN = pathlib.Path(pgserver.__file__).parent / "pginstall" / "bin"
DATA = pathlib.Path(os.environ.get("BM_PGDATA", HERE / ".dev" / "pgdata"))
CONN = None
AUDIT = []


def _pg_start():
    DATA.parent.mkdir(parents=True, exist_ok=True)
    fresh = not (DATA / "PG_VERSION").exists()
    if fresh:
        subprocess.run([str(BIN / "initdb.exe"), "-D", str(DATA), "-U", "postgres", "-A", "trust", "-E", "UTF8", "--locale=C"],
                       check=True, capture_output=True)
    if subprocess.run([str(BIN / "pg_ctl.exe"), "-D", str(DATA), "status"], capture_output=True).returncode != 0:
        subprocess.run([str(BIN / "pg_ctl.exe"), "-D", str(DATA), "-o", f"-h 127.0.0.1 -p {PORT}", "-l", str(DATA.parent / "pg.log"),
                        "-w", "start"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with psycopg.connect(f"host=127.0.0.1 port={PORT} user=postgres dbname=postgres", autocommit=True) as c:
        c.execute("drop schema if exists ops cascade; drop schema if exists iam cascade")
        c.execute("do $$ begin if not exists (select from pg_roles where rolname = 'pulse_app') then create role pulse_app; end if; end $$")
        c.execute("create schema ops; create schema iam")
        c.execute("create table iam.users (id uuid primary key default gen_random_uuid(), emp_code text unique not null, display_name text not null,"
                  " designation text, hr_department text, location_name text, status text not null default 'active')")
        c.execute("insert into iam.users (emp_code, display_name, designation, hr_department, location_name, status) values"
                  " ('V10001','ASHA SHARMA','Buyer','B&M','HO','active'), ('V10002','RAVI KUMAR','Merchandiser','B&M','HO','active'),"
                  " ('V10003','LEFT PERSON','Buyer','B&M','HO','left'), ('TEST01','Test Head','B&M Head','B&M','HO','active')")
        c.execute((STAGE / "db" / "migrations" / "0024_bm_actions.sql").read_text(encoding="utf-8"))


def _pg_stop():
    subprocess.run([str(BIN / "pg_ctl.exe"), "-D", str(DATA), "-m", "fast", "stop"], capture_output=True)


def _j(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, datetime):
        return v.isoformat(sep=" ")
    if isinstance(v, date):
        return v.isoformat()
    return v


class GatewayError(Exception):
    status = 502


def run_sql(code, sql, binds, key_parts, user_id, cache_seconds=300, max_rows=50000, bucket="t2", limit=0, executor=None):
    global CONN
    if CONN is None:
        CONN = sfconn.connect(warehouse="COMPUTE_WH", database="V2RETAIL", verbose=False)
    cur = CONN.cursor()
    cur.execute(sql, binds)
    cols = [d[0] for d in cur.description]
    rows = cur.fetchmany(max_rows + 1)
    return {"columns": cols, "rows": [[_j(v) for v in r] for r in rows[:max_rows]], "truncated": len(rows) > max_rows}


@contextlib.contextmanager
def tx(scope=None, writer=False):
    with psycopg.connect(f"host=127.0.0.1 port={PORT} user=postgres dbname=postgres", row_factory=dict_row) as c:
        with c.transaction():
            with c.cursor() as cur:
                yield cur


class Ctx:
    user_id = "test"
    emp_code = "TEST01"
    display_name = "Test Head"
    perms = {"bm.cockpit.view", "bm.cockpit.act"}

    def can(self, p):
        return p in self.perms


def require(*perms):
    def dep():
        c = Ctx()
        if not all(p in c.perms for p in perms):
            from fastapi import HTTPException
            raise HTTPException(403, "Forbidden")
        return c
    return dep


pulse = types.ModuleType("pulse"); pulse.__path__ = []
data = types.ModuleType("pulse.data"); data.__path__ = []
gw = types.ModuleType("pulse.data.gateway"); gw.run_sql = run_sql; gw.GatewayError = GatewayError
iam = types.ModuleType("pulse.iam"); iam.__path__ = []
ctxm = types.ModuleType("pulse.iam.context"); ctxm.Ctx = Ctx
web = types.ModuleType("pulse.web"); web.require = require
db = types.ModuleType("pulse.db"); db.tx = tx
audit = types.ModuleType("pulse.audit"); audit.action = lambda cur, ctx, name, *a, **k: AUDIT.append((name, a))
modules = types.ModuleType("pulse.modules"); modules.__path__ = []
pulse.data, pulse.iam, pulse.web, pulse.db, pulse.audit, data.gateway, iam.context = data, iam, web, db, audit, gw, ctxm
for m in (pulse, data, gw, iam, ctxm, web, db, audit, modules):
    sys.modules[m.__name__] = m
spec = importlib.util.spec_from_file_location("pulse.modules.bm_cockpit", STAGE / "pulse" / "modules" / "bm_cockpit.py")
bm = importlib.util.module_from_spec(spec); sys.modules[spec.name] = bm; spec.loader.exec_module(bm)

from fastapi import FastAPI  # noqa: E402

app = FastAPI()
app.include_router(bm.router)
