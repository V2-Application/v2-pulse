"""Pure logic: paste parser, freshness rules, contract validation, gateway scope injection, schedules."""
from datetime import datetime, timedelta, timezone

import pytest

from pulse.data import contracts, gateway
from pulse.db import Scope
from pulse.modules import report_import as rimp
from pulse.worker import next_run


def flat(nodes):
    return [(d, n.type, n.name, n.ref_kind, n.ref, bool(n.error)) for d, n in rimp.walk(nodes)]


def test_outline_with_spaces_tabs_and_bullets():
    text = "Sales\n  Daily\n    - TD-MTD | report:RXL\n\tWeekly\nStock\n  Ageing | portal:report-portal\n"
    assert flat(rimp.parse(text)) == [
        (0, "folder", "Sales", None, None, False), (1, "folder", "Daily", None, None, False),
        (2, "item", "TD-MTD", "report", "RXL", False), (1, "folder", "Weekly", None, None, False),
        (0, "folder", "Stock", None, None, False), (1, "item", "Ageing", "portal", "report-portal", False)]


def test_outline_flags_skipped_levels_and_bad_links():
    nodes = rimp.parse("A\n      B\nC\n  Bad | ftp://x\n")
    errs = {n.name: n.error for _, n in rimp.walk(nodes) if n.error}
    assert "B" in errs and "more than one level" in errs["B"]
    assert "Bad" in errs


def test_excel_paste_repeats_blank_leading_cells():
    text = "Sales\tDaily\tTD | report:RXL\n\t\tDash | https://x.y/z\n\tMonthly\nStock\tAgeing | portal:p1\n"
    assert flat(rimp.parse(text)) == [
        (0, "folder", "Sales", None, None, False), (1, "folder", "Daily", None, None, False),
        (2, "item", "TD", "report", "RXL", False), (2, "item", "Dash", "link", "https://x.y/z", False),
        (1, "folder", "Monthly", None, None, False), (0, "folder", "Stock", None, None, False),
        (1, "item", "Ageing", "portal", "p1", False)]


def test_duplicate_sibling_folders_merge():
    nodes = rimp.merge_duplicates(rimp.parse("Sales\n  A\nsales\n  B\n"))
    assert len(nodes) == 1 and [c.name for c in nodes[0].children] == ["A", "B"]


def test_freshness_thresholds():
    now = datetime(2026, 10, 13, 12, tzinfo=timezone.utc)
    assert contracts.freshness(None, 60, now) == "unknown"
    assert contracts.freshness(now - timedelta(minutes=110), 60, now) == "ok"      # 1.5 x 60 + 30
    assert contracts.freshness(now - timedelta(minutes=170), 60, now) == "stale"
    assert contracts.freshness(now - timedelta(minutes=200), 60, now) == "late"


C = {"freshness_column": "d", "min_rows": 2, "max_swing_pct": 20, "allow_backward": False}
T = datetime(2026, 10, 12, tzinfo=timezone.utc)


def test_contract_rejects_few_rows_big_swing_and_backward_dates():
    rows = [{"d": T}, {"d": T}]
    assert contracts.validate(C, rows[:1], None, None)[0] is False
    assert contracts.validate(C, rows, 10, None)[0] is False                          # 80% drop
    ok, as_of, why = contracts.validate(C, rows, None, T + timedelta(days=1))         # date went backwards
    assert not ok and "backwards" in why
    assert contracts.validate(C, rows, 2, T) == (True, T, None)


def test_gateway_scope_predicate_and_params():
    assert gateway.scope_sql("store_code", Scope(all=True)) == ("1=1", {})
    assert gateway.scope_sql("store_code", Scope()) == ("1=0", {})
    pred, binds = gateway.scope_sql("store_code", Scope(sites=["S1", "S2"]))
    assert pred == "upper(store_code) in (%(__s0)s, %(__s1)s)" and binds == {"__s0": "S1", "__s1": "S2"}
    with pytest.raises(gateway.GatewayError):
        gateway.scope_sql("x; drop table y", Scope(sites=["S1"]))
    spec = {"n": {"type": "int", "required": True}, "z": {"type": "str", "max_len": 3, "choices": ["Z1", "Z2"]}}
    assert gateway.bind_params(spec, {"n": "5", "z": "Z1"}) == {"n": 5, "z": "Z1"}
    for bad in ({}, {"n": "x"}, {"n": 1, "z": "Z9"}):
        with pytest.raises(gateway.GatewayError):
            gateway.bind_params(spec, bad)


def test_schedules_are_ist():
    now = datetime(2026, 10, 13, 2, 0, tzinfo=timezone.utc)                           # 07:30 IST
    assert next_run("daily:07:31,14:01", now) == datetime(2026, 10, 13, 2, 1, tzinfo=timezone.utc)
    assert next_run("daily:07:00", now) == datetime(2026, 10, 14, 1, 30, tzinfo=timezone.utc)
    assert next_run("every:10m", now) == now + timedelta(minutes=10)
    assert next_run("manual", now) is None
