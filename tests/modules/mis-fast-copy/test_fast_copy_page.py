"""MIS workspace > Fast Copy (pulse/modules/mis_fast_copy_admin.py): who may change what, on the test Postgres (tests/conftest.py)."""
import pytest

from pulse import db
from pulse.config import settings
from pulse.modules import mis_fast_copy as fc
from pulse.modules import mis_fast_copy_store as store
from pulse.modules import mis_sf_table as sft

API = "/api/v1/mis/fast-copy"
T, V = "REPORTING.T_X", "SILVER.VW_X"


def sql(q, p=()):
    with db.tx() as cur:
        cur.execute(q, p)
        return cur.fetchall() if cur.description else None


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    sql("update ops.fast_copy_setting set enabled = true, memory_gb = 3, threads = 4, env_imported = false")
    sql("update ops.fast_copy_table set enabled = false, refresh_requested_at = null, delete_requested_at = null, info = null")
    sql("update ops.job_request set claimed_at = now()")
    reg = {"V2RETAIL." + n: {"name": "V2RETAIL." + n, "type": t} for n, t in ((T, "Table"), (V, "View"))}
    monkeypatch.setattr(sft, "registered", lambda refresh=False: reg)
    monkeypatch.setattr(fc, "_dir", lambda: tmp_path)
    monkeypatch.setattr(store, "_C", {"at": 0.0, "val": store.Config()})


def sign_in(client, code):
    client.base_url = "http://127.0.0.1"   # any other host name is sent to the V2Pulse address
    assert client.post("/auth/dev/login", json={"emp_code": code}).status_code == 200
    client.headers["X-CSRF-Token"] = client.cookies.get("pulse_csrf")
    return client


@pytest.fixture
def admin(client):
    return sign_in(client, "A0001")


def row(client, name):
    return next(t for t in client.get(API).json()["tables"] if t["name"] == name)


def waiting():
    return sql("select count(*) n from ops.job_request where job_code = 'mis_fast_copy' and claimed_at is null")[0]["n"]


def test_only_mis_admins(client):
    sign_in(client, "H0001")
    assert client.get(API).status_code == 403
    assert client.put(f"{API}/tables/{T}", json={"enabled": True}).status_code == 403
    assert client.put(f"{API}/settings", json={"enabled": False, "memory_gb": 3, "threads": 4, "every_min": 10}).status_code == 403
    assert store.config().on


def test_on_and_off_without_a_restart(admin):
    assert row(admin, T)["enabled"] is False and not fc.enabled(T)
    assert admin.put(f"{API}/tables/{T}", json={"enabled": True}).status_code == 200
    assert fc.enabled("V2RETAIL." + T) and row(admin, T)["enabled"] and waiting() == 1
    assert row(admin, T)["source"] == "Snowflake"      # no copy yet
    assert admin.put(f"{API}/tables/{T}", json={"enabled": False}).status_code == 200
    assert not fc.enabled(T)
    h = admin.get(API).json()["history"]
    assert [(x["action"], x["table"]) for x in h[:2]] == [("mis.fast_copy.off", T), ("mis.fast_copy.on", T)] and h[0]["by"] == "Admin Person"


def test_a_view_or_an_unknown_table_is_refused(admin):
    assert "view" in admin.put(f"{API}/tables/{V}", json={"enabled": True}).json()["detail"]
    assert admin.put(f"{API}/tables/REPORTING.T_OTHER", json={"enabled": True}).status_code == 404
    assert admin.put(f"{API}/tables/OTHERDB.REPORTING.T_X", json={"enabled": True}).status_code == 422
    assert store.config().tables == frozenset()


def test_the_main_switch_and_the_limits(admin):
    admin.put(f"{API}/tables/{T}", json={"enabled": True})
    s = {"enabled": False, "memory_gb": 5, "threads": 2, "every_min": 15}
    assert admin.put(f"{API}/settings", json=s).status_code == 200
    assert fc.names() == set() and fc._limits() == (5, 2)
    got = admin.get(API).json()
    assert {k: got["settings"][k] for k in s} == s and got["history"][0]["details"]["changed"]["memory_gb"] == [3, 5]
    assert sql("select schedule from ops.job where code = 'mis_fast_copy'")[0]["schedule"] == "every:15m"
    assert admin.post(f"{API}/tables/{T}/refresh").status_code == 409
    for bad in ({"memory_gb": 0}, {"memory_gb": 17}, {"threads": 0}, {"every_min": 1}):
        assert admin.put(f"{API}/settings", json={**s, **bad}).status_code == 422
    admin.put(f"{API}/settings", json={"enabled": True, "memory_gb": 3, "threads": 4, "every_min": 10})
    assert fc.enabled(T)


def test_refresh_now_is_taken_once(admin):
    assert admin.post(f"{API}/tables/{T}/refresh").status_code == 409
    admin.put(f"{API}/tables/{T}", json={"enabled": True})
    assert admin.post(f"{API}/tables/{T}/refresh").status_code == 200 and row(admin, T)["refresh_requested"]
    assert waiting() == 1 and store.requests() == {T}
    at = store.requested("V2RETAIL." + T)
    assert at and store.requested("V2RETAIL." + T) == at            # still there after a restart in the middle of the copy
    store.request_done("V2RETAIL." + T, at)
    assert store.requested("V2RETAIL." + T) is None


def test_delete_only_when_off_and_not_after_switching_on_again(admin, tmp_path):
    admin.put(f"{API}/tables/{T}", json={"enabled": True})
    assert admin.post(f"{API}/tables/{T}/delete-copy").status_code == 409
    for f in ("reporting.t_x.json", "reporting.t_x.1.duckdb", "reporting.t_x.1.duckdb.wal", "reporting.t_x_other.1.duckdb"):
        (tmp_path / f).write_text("{}")
    admin.put(f"{API}/tables/{T}", json={"enabled": False})
    assert admin.post(f"{API}/tables/{T}/delete-copy").status_code == 200 and row(admin, T)["deleting"]
    admin.put(f"{API}/tables/{T}", json={"enabled": True})
    assert store.deletes() == set()
    admin.put(f"{API}/tables/{T}", json={"enabled": False})
    assert store.deletes() == set()
    admin.post(f"{API}/tables/{T}/delete-copy")
    fc._deletes()
    assert [f.name for f in tmp_path.iterdir()] == ["reporting.t_x_other.1.duckdb"] and not row(admin, T)["deleting"]


def test_status_as_the_worker_writes_it(admin):
    admin.put(f"{API}/tables/{T}", json={"enabled": True})
    store.mark("V2RETAIL." + T, state="copying", note="main: 3 of 10 parts downloaded", pct=30)
    r = row(admin, T)
    assert (r["state"], r["pct"]) == ("copying", 30)
    store.mark(T, state="failed", note=None, pct=None, error="no space")
    assert row(admin, T)["error"] == "no space" and row(admin, T)["error_at"]
    store.mark(T, state="ready", error=None, info={"rows": 5, "mb": 1, "build_id": "2026-12-23 16:50:04.408 -0800", "sig": {}})
    r = row(admin, T)
    assert r["error"] is None and r["info"]["rows"] == 5 and r["data_of"] == "24-Dec 06:20 IST"
    sql("update ops.fast_copy_setting set worker_at = null")
    assert admin.get(API).json()["worker"]["late"]
    store.heartbeat("D:\\x", 100)
    assert not admin.get(API).json()["worker"]["late"]


def test_env_bat_is_taken_over_once(monkeypatch):
    env = {"v": ""}
    monkeypatch.setattr(store, "settings", lambda: settings().model_copy(update={"fast_copy": env["v"]}))

    def start():
        with db.tx() as cur:
            store.import_env(cur)
        store.forget()
        return store.config().tables
    assert start() == frozenset()                       # dev, without the setting, starts first
    env["v"] = "REPORTING.T_ENV1, v2retail.reporting.t_env2"
    assert start() >= {"REPORTING.T_ENV1", "REPORTING.T_ENV2"}
    sql("update ops.fast_copy_table set enabled = false where name = 'REPORTING.T_ENV1'")
    assert "REPORTING.T_ENV1" not in start()            # switched off on the page: env.bat does not bring it back


def test_remove_switches_off_and_deletes(admin, tmp_path):
    assert admin.post(f"{API}/tables/{T}/remove").status_code == 409     # nothing there
    admin.put(f"{API}/tables/{T}", json={"enabled": True})
    for f in ("reporting.t_x.json", "reporting.t_x.1.duckdb"):
        (tmp_path / f).write_text("{}")
    assert admin.post(f"{API}/tables/{T}/remove").status_code == 200
    r = row(admin, T)
    assert not r["enabled"] and r["deleting"] and not fc.enabled(T)
    fc._deletes()
    assert not list(tmp_path.iterdir()) and not row(admin, T)["deleting"]
    assert admin.get(API).json()["history"][0]["action"] == "mis.fast_copy.remove"


def test_many_tables_at_once(admin):
    def bulk(action, *names):
        return admin.post(f"{API}/bulk", json={"names": list(names), "action": action})
    assert bulk("on", T, V).status_code == 422 and not fc.enabled(T)     # all or none
    assert bulk("on", T).json()["done"] == [T] and fc.enabled(T)
    assert bulk("on", T).json()["done"] == []                            # already on
    assert bulk("refresh", T).json()["done"] == [T] and store.requests() == {T}
    assert bulk("off", T).json()["done"] == [T] and not fc.enabled(T)
    assert bulk("remove", T).json()["done"] == []                        # no copy
    assert bulk("explode", T).status_code == 422


def test_only_mis_admins_remove(client):
    sign_in(client, "H0001")
    assert client.post(f"{API}/tables/{T}/remove").status_code == 403
    assert client.post(f"{API}/bulk", json={"names": [T], "action": "remove"}).status_code == 403
    assert client.get(f"{API}/reports").status_code == 403


def test_the_age_of_the_plan_columns(admin):
    s = {"enabled": True, "memory_gb": 3, "threads": 4, "every_min": 10}
    assert store.config().plan_min is None
    assert admin.put(f"{API}/settings", json={**s, "plan_age_min": 60}).status_code == 200
    assert store.config().plan_min == 60 and admin.get(API).json()["settings"]["plan_age_min"] == 60
    assert admin.put(f"{API}/settings", json={**s, "every_min": 60, "plan_age_min": 60}).status_code == 422
    assert admin.put(f"{API}/settings", json={**s, "plan_age_min": 7}).status_code == 422
    assert admin.put(f"{API}/settings", json=s).status_code == 200 and store.config().plan_min is None
