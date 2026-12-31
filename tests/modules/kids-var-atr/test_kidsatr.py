"""KIDS VAR ATR save endpoint (fake cursor and gateway: no Postgres, no Snowflake)."""
import contextlib
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from pulse.modules import kidsatr as k


@pytest.fixture
def run(monkeypatch):
    calls = []

    def go(row, **body):
        def ex(sql, binds, *_):
            calls.append((sql.split()[0], binds))
            return ([row] if row and sql.startswith("select") else [], None)
        monkeypatch.setattr(k.gateway, "_execute", ex)
        monkeypatch.setattr(k.db, "tx", lambda: contextlib.nullcontext(SimpleNamespace(execute=lambda *a: calls.append(("pg", a)))))
        monkeypatch.setattr(k, "_master", lambda *a: {"id": 1})
        monkeypatch.setattr(k.audit, "action_now", lambda *a, **kw: None)
        return k.save(k.AtrIn(**body), None, SimpleNamespace(display_name="A", emp_code="V1"))
    go.calls = calls
    return go


def row(sys="OPEN", user=None):
    return {"SYS_STATUS": sys, "SYS_REASON": "SIZE CORRECTED" if sys == "CLOSED" else None, "USER_STATUS": user, "USER_REMARKS": None}


@pytest.mark.unit
def test_close_updates_list_and_history(run):
    r = run(row(), key="1132142343003", status="CLOSED", remarks=" size \n changed ")
    assert r["status"] == "CLOSED" and r["remarks"] == "size changed"
    assert [c[0] for c in run.calls] == ["select", "update", "insert", "pg", "pg"]
    assert run.calls[2][1]["os"] == "OPEN"


@pytest.mark.unit
def test_reopen(run):
    assert run(row(user="CLOSED"), key="1", status="OPEN")["status"] == "OPEN"


@pytest.mark.unit
@pytest.mark.parametrize("r,key,code", [(None, "1", 404), (row(), "1' or 1=1", 422), (row("CLOSED"), "1", 409)])
def test_refused_without_writing(run, r, key, code):
    with pytest.raises(HTTPException) as e:
        run(r, key=key, status="OPEN")
    assert e.value.status_code == code
    assert not [c for c in run.calls if c[0] in ("update", "insert")]
