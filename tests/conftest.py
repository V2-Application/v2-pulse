"""Tests run against a real Postgres (the dev instance from scripts/devdb.py) in a fresh
database `pulse_test`, recreated per session. Row-level security cannot be tested on mocks."""
import os
import subprocess
import pathlib

import pgserver
import psycopg
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
BIN = pathlib.Path(pgserver.__file__).parent / "pginstall" / "bin"
PG = "postgresql://postgres@127.0.0.1:55432/postgres"

os.environ.update({
    "PULSE_ENV": "dev",
    "PULSE_DATABASE_URL": "postgresql://pulse_app:pulse_app@127.0.0.1:55432/pulse_test",
    "PULSE_DATABASE_OWNER_URL": "postgresql://pulse_owner:pulse_owner@127.0.0.1:55432/pulse_test",
    "PULSE_BOOTSTRAP_ADMINS": "A0001",
    "PULSE_FILES_ROOT": str(ROOT / ".dev" / "files"),
})


@pytest.fixture(scope="session", autouse=True)
def database():
    clean = {k: v for k, v in os.environ.items() if not k.startswith("PULSE_")}   # devdb migrates the dev db, not pulse_test
    subprocess.run([str(ROOT / ".venv" / "Scripts" / "python.exe"), str(ROOT / "scripts" / "devdb.py"), "start"],
                   check=True, capture_output=True, env=clean, cwd=str(ROOT / "scripts"))
    with psycopg.connect(PG, autocommit=True) as c:
        c.execute("select pg_terminate_backend(pid) from pg_stat_activity where datname = 'pulse_test'")
        c.execute("drop database if exists pulse_test")
        c.execute("create database pulse_test owner pulse_owner")
    with psycopg.connect("postgresql://postgres@127.0.0.1:55432/pulse_test", autocommit=True) as c:
        c.execute("revoke all on schema public from public; grant connect on database pulse_test to pulse_app")
    from pulse.migrate import migrate
    migrate(quiet=True)
    from pulse import db, seed
    with db.tx() as cur:
        seed.run(cur)
    from pulse.sync import hr
    with db.tx(writer=True) as cur:
        hr.apply(cur, FIXTURE)
    yield
    db.close_pool()


def emp(code, name, loc, dept=1, desig="EXECUTIVE", email=None, active=True):
    return {"emp_code": code, "display_name": name, "email": email, "mobile": "9876543210", "designation": desig,
            "department_id": dept, "department_name": {1: "HR", 2: "SCM", 3: "RETAIL OPERATIONS"}[dept],
            "location_code": loc, "location_name": {"RH01": "HO-NEW", "DH24": "FRKH-NGR-RDC"}.get(loc, loc),
            "reports_to": None, "is_active": active}


FIXTURE = {
    "stores": [
        {"store_code": "S1", "store_name": "Store One", "state": None, "zone_code": "Z1", "region_code": "R1",
         "cluster_code": "C1", "zone_head_ecode": "Z0001", "region_head_ecode": None, "cluster_head_ecode": "C0001",
         "cluster_head_name": "Cluster Head"},
        {"store_code": "S2", "store_name": "Store Two", "state": None, "zone_code": "Z1", "region_code": "R1",
         "cluster_code": "C1", "zone_head_ecode": "Z0001", "region_head_ecode": None, "cluster_head_ecode": "C0001",
         "cluster_head_name": "Cluster Head"},
        {"store_code": "S3", "store_name": "Store Three", "state": None, "zone_code": "Z1", "region_code": "R1",
         "cluster_code": "C2", "zone_head_ecode": "Z0001", "region_head_ecode": None, "cluster_head_ecode": None,
         "cluster_head_name": None},
    ],
    "locations": [{"location_code": c, "location_name": n, "location_type": None, "is_active": True}
                  for c, n in (("S1", "Store One"), ("S2", "Store Two"), ("S3", "Store Three"), ("RH01", "HO-NEW"),
                               ("DH24", "FRKH-NGR-RDC"))],
    "departments": [{"department_id": 1, "department_name": "HR"}, {"department_id": 2, "department_name": "SCM"},
                    {"department_id": 3, "department_name": "RETAIL OPERATIONS"}],
    "employees": [
        emp("A0001", "Admin Person", "RH01", 1, email="admin@v2kart.com"),
        emp("H0001", "Hr Person", "RH01", 1, email="hr@v2kart.com"),
        emp("W0001", "Rdc Person", "DH24", 2),
        emp("M0001", "Store Manager One", "S1", 3, desig="SM"),
        emp("S0002", "Staff Two", "S2", 3, desig="CASHIER"),
        emp("C0001", "Cluster Head", "S1", 3, desig="ASM"),
        emp("Z0001", "Zone Head", "RH01", 3, desig="ZONAL HEAD"),
        emp("X0001", "Shared Mail One", "S3", 3, email="abc@gmail.com"),
        emp("X0002", "Shared Mail Two", "S3", 3, email="abc@gmail.com"),
        emp("L0001", "Already Left", "S3", 3, active=False),
    ],
}


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient
    from pulse.app import app
    with TestClient(app, client=("127.0.0.1", 50000)) as c:
        yield c


def login(client, code):
    r = client.post("/auth/dev/login", json={"emp_code": code})
    assert r.status_code == 200, r.text
    client.headers["X-CSRF-Token"] = client.cookies.get("pulse_csrf")
    return client
