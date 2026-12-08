"""Row-level security, scope resolution, append-only logs and the HR sync guard."""
import psycopg
import pytest

from pulse import db
from pulse.db import Scope
from pulse.iam.resolve import load_ctx


def _uid(code):
    with db.tx() as cur:
        cur.execute("select id from iam.users where emp_code = %s", (code,))
        return str(cur.fetchone()["id"])


def _fill_store_directory():
    with db.tx(writer=True) as cur:
        cur.execute("delete from snap.store_directory")
        for s in ("S1", "S2", "S3"):
            cur.execute("insert into snap.store_directory (store_code, store_name) values (%s, %s)", (s, s))


def test_rls_limits_rows_to_scope():
    _fill_store_directory()
    with db.tx(Scope(sites=["S1"])) as cur:
        cur.execute("select store_code from snap.store_directory")
        assert [r["store_code"] for r in cur.fetchall()] == ["S1"]
    with db.tx(Scope(all=True)) as cur:
        cur.execute("select count(*) n from snap.store_directory")
        assert cur.fetchone()["n"] == 3
    with db.tx() as cur:   # no scope at all -> nothing
        cur.execute("select count(*) n from snap.store_directory")
        assert cur.fetchone()["n"] == 0


def test_rls_blocks_writes_outside_refresh_jobs():
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with db.tx(Scope(all=True)) as cur:
            cur.execute("insert into snap.store_directory (store_code, store_name) values ('S9', 'x')")
    with db.tx(Scope(all=True)) as cur:   # delete silently matches nothing without the writer flag
        cur.execute("delete from snap.store_directory")
        assert cur.rowcount == 0


def test_audit_is_append_only_for_app_role():
    with db.tx() as cur:
        cur.execute("insert into audit.event (action) values ('test.append')")
    for sql in ("update audit.event set action = 'tampered'", "delete from audit.event", "delete from audit.access"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with db.tx() as cur:
                cur.execute(sql)


def test_scope_cluster_head_sees_cluster_stores_only():
    with db.tx() as cur:
        ctx = load_ctx(cur, _uid("C0001"))
    assert not ctx.scope.all
    assert {"S1", "S2"} <= set(ctx.scope.sites) and "S3" not in ctx.scope.sites
    assert "AREA_MGR" in ctx.roles and "STORE_STAFF" in ctx.roles


def test_scope_zone_head_sees_whole_zone():
    with db.tx() as cur:
        ctx = load_ctx(cur, _uid("Z0001"))
    assert {"S1", "S2", "S3"} <= set(ctx.scope.sites)
    assert "ZONAL_HEAD" in ctx.roles and "HO_STAFF" in ctx.roles


def test_store_staff_sees_own_store_and_store_manager_rule():
    with db.tx() as cur:
        staff = load_ctx(cur, _uid("S0002"))
        mgr = load_ctx(cur, _uid("M0001"))
    assert staff.scope.sites == ["S2"] and staff.scope_label.startswith("Store")
    assert "STORE_MGR" in mgr.roles and "STORE_MGR" not in staff.roles


def test_bootstrap_admin_has_company_scope_and_department_from_hr():
    with db.tx() as cur:
        admin = load_ctx(cur, _uid("A0001"))
        hr = load_ctx(cur, _uid("H0001"))
    assert admin.scope.all and "PORTAL_ADMIN" in admin.roles
    assert hr.depts == ["HR"] and "HR" in hr.roles      # HR dept mapped by keyword, HR rule applies at HO


def test_shared_placeholder_emails_are_dropped_and_leavers_not_loaded():
    with db.tx() as cur:
        cur.execute("select emp_code, email from iam.users where emp_code in ('X0001','X0002','A0001','L0001') order by 1")
        rows = {r["emp_code"]: r["email"] for r in cur.fetchall()}
    assert rows == {"A0001": "admin@v2kart.com", "X0001": None, "X0002": None}


def test_hr_sync_refuses_mass_deactivation():
    from conftest import FIXTURE
    from pulse.sync import hr
    gutted = {**FIXTURE, "employees": [e for e in FIXTURE["employees"] if e["emp_code"] == "A0001"]}
    with pytest.raises(hr.SyncAborted):
        with db.tx(writer=True) as cur:
            hr.apply(cur, gutted)
    with db.tx() as cur:
        cur.execute("select count(*) n from iam.users where status = 'active'")
        assert cur.fetchone()["n"] == 9          # nothing was written
