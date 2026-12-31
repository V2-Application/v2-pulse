"""BIG SIZE ATR save endpoint (fake cursor and gateway: no Postgres, no Snowflake)."""
import contextlib
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from pulse.modules import bigsizeatr as k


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


@pytest.mark.unit
def test_save_writes_table_and_history(run):
    r = run({"GAP_STATUS": "OPEN", "GAP_REMARKS": None}, key="1132142343003", status="CLOSED", remarks=" moved \n to B- ")
    assert r["status"] == "CLOSED" and r["remarks"] == "moved to B-"
    assert [c[0] for c in run.calls] == ["select", "merge", "insert", "pg", "pg"]
    assert run.calls[2][1]["os"] == "OPEN"


@pytest.mark.unit
@pytest.mark.parametrize("row,key,code", [(None, "1", 404), ({"GAP_STATUS": "OPEN", "GAP_REMARKS": None}, "1' or 1=1", 422)])
def test_refused_without_writing(run, row, key, code):
    with pytest.raises(HTTPException) as e:
        run(row, key=key, status="OPEN")
    assert e.value.status_code == code
    assert not [c for c in run.calls if c[0] in ("merge", "insert")]
