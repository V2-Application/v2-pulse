"""One question to Snowflake for all server processes (pulse/modules/mis_sf_meta.py), on the test Postgres (tests/conftest.py).
Run: python -m pytest tests/modules/mis-sf-meta"""
import json
import subprocess
import sys
import threading
import time
import types

import pytest

from pulse import db
from pulse.modules import mis_fast_copy as fc
from pulse.modules import mis_sf_meta as meta
from pulse.modules import mis_sf_table as sft


def sql(q, p=()):
    with db.tx() as cur:
        cur.execute(q, p)
        return cur.fetchall() if cur.description else None


@pytest.fixture(autouse=True)
def clean():
    sql("delete from ops.sf_meta")
    sql("delete from ops.sf_meta_lease")
    fc._SIG.clear()


class Snow:
    """INFORMATION_SCHEMA with these tables; remembers what it was asked."""

    def __init__(self, slow=0.0, **tables):
        self.t, self.asked, self.slow, self.cols = {"R." + k: v for k, v in tables.items()}, [], slow, ["X", "Y"]

    def __call__(self, q, params=None):
        names = [f"{a}.{b}" for a, b in zip(params[::2], params[1::2])]
        self.asked.append(names)
        time.sleep(self.slow)
        have = [n for n in names if n in self.t]
        if "INFORMATION_SCHEMA.COLUMNS" in q:
            self.asked[-1] = "columns of " + names[0]
            return [], [(c, "number", 0) for n in have for c in self.cols]
        return [], [(n, self.t[n], 60, "BASE TABLE") for n in have]


def older(seconds):
    sql("update ops.sf_meta set read_at = read_at - %s * interval '1 second'", (seconds,))


def test_the_second_question_is_answered_by_the_first():
    s = Snow(A="v1")
    assert meta.changed(["R.A"], 300, s)[0] == {"R.A": ["v1", "BASE TABLE", 60]}
    s.t["R.A"] = "v2"
    got, age = meta.changed(["R.A"], 300, s)
    assert got["R.A"][0] == "v1" and 0 <= age < 5 and len(s.asked) == 1
    older(301)
    assert meta.changed(["R.A"], 300, s)[0]["R.A"][0] == "v2" and len(s.asked) == 2


def test_one_query_renews_every_table_in_use():
    s = Snow(A="a", B="b", C="c")
    for n in "ABC":
        meta.changed(["R." + n], 300, s)
    older(400)
    sql("update ops.sf_meta set asked_at = now() - interval '2 days' where name = 'R.C'")
    s.asked.clear()
    meta.changed(["R.A"], 300, s), meta.changed(["R.B"], 300, s)
    assert s.asked == [["R.A", "R.B"]]   # C: nobody asked for it in a day


def test_the_real_age_is_given():
    s = Snow(A="a")
    meta.changed(["R.A"], 300, s)
    older(200)
    assert 200 <= meta.changed(["R.A"], 300, s)[1] < 210


def test_a_missing_table_is_asked_again_soon():
    s = Snow()
    assert meta.changed(["R.A"], 300, s)[0] == {"R.A": None}
    meta.changed(["R.A"], 300, s)
    assert len(s.asked) == 1
    older(meta.MISSING_S + 1)
    s.t["R.A"] = "v1"
    assert meta.changed(["R.A"], 300, s)[0]["R.A"][0] == "v1"


def test_many_at_once_ask_one_time():
    s, out = Snow(slow=.6, A="v1"), []
    ts = [threading.Thread(target=lambda: out.append(meta.changed(["R.A"], 300, s)[0]["R.A"][0])) for _ in range(8)]
    [t.start() for t in ts], [t.join() for t in ts]
    assert out == ["v1"] * 8 and len(s.asked) == 1


def test_while_another_asks_a_younger_than_stale_answer_is_used():
    s = Snow(A="v1")
    meta.changed(["R.A"], 300, s)
    older(400)
    assert meta._claim("changed")
    got, age = meta.changed(["R.A"], 300, s, stale=900)
    assert got["R.A"][0] == "v1" and age >= 400 and len(s.asked) == 1


def test_a_stopped_process_does_not_hold_the_others_up(monkeypatch):
    s = Snow(A="v1")
    monkeypatch.setattr(meta, "WAIT_S", .5)
    assert meta._claim("changed")
    with pytest.raises(meta.Unshared):
        meta.changed(["R.A"], 300, s)
    assert fc._shared_sig(s, "V2RETAIL.R.A", [], 300) == ({"R.A": "v1"}, 0.0)   # asks Snowflake itself
    sql("update ops.sf_meta_lease set until = now() - interval '1 second'")
    assert meta._claim("changed")


def test_a_failed_query_frees_the_lease():
    def broken(q, params=None):
        raise RuntimeError("Snowflake away")
    with pytest.raises(RuntimeError, match="away"):
        meta.changed(["R.A"], 300, broken)
    assert meta.changed(["R.A"], 300, Snow(A="v1"))[0]["R.A"][0] == "v1"


def test_an_older_answer_never_replaces_a_newer_one():
    early = meta.now()
    time.sleep(.05)
    meta.put({"R.A": ["new", "BASE TABLE", 1]}, meta.now())
    meta.put({"R.A": ["old", "BASE TABLE", 1]}, early)
    assert meta.changed(["R.A"], 300, None)[0]["R.A"][0] == "new"


def test_without_postgres_snowflake_is_asked_as_before(monkeypatch):
    monkeypatch.setattr(meta, "_pg", lambda *a: (_ for _ in ()).throw(meta.Unshared("no table")))
    s = Snow(A="v1")
    assert fc._shared_sig(s, "V2RETAIL.R.A", [], 300)[0] == {"R.A": "v1"}
    monkeypatch.setattr(sft, "_read", s)
    assert sft._columns("V2RETAIL.R.A") == (("X", "NUMBER", 0), ("Y", "NUMBER", 0))


def test_columns_are_read_again_only_after_a_change(monkeypatch):
    s = Snow(A="v1", B="v1")
    monkeypatch.setattr(sft, "_read", s)
    assert sft._columns("V2RETAIL.R.A") == sft._columns("V2RETAIL.R.A") == (("X", "NUMBER", 0), ("Y", "NUMBER", 0))
    assert s.asked == [["R.A"], "columns of R.A"]
    older(sft.COL_CHECK_S + 1)
    sft._columns("V2RETAIL.R.A")
    assert s.asked[2:] == [["R.A"]]                          # looked at again, not changed: no column query
    older(sft.COL_CHECK_S + 1)
    s.t["R.A"], s.cols = "v2", ["X", "Y", "Z"]
    assert len(sft._columns("V2RETAIL.R.A")) == 3 and s.asked[3:] == [["R.A"], "columns of R.A"]


def test_columns_of_a_missing_table_are_empty(monkeypatch):
    s = Snow()
    monkeypatch.setattr(sft, "_read", s)
    assert sft._columns("V2RETAIL.R.A") == () and s.asked == [["R.A"]]


def test_a_new_column_builds_the_explorer_again(monkeypatch):
    s, name = Snow(A="v1"), "V2RETAIL.R.A"
    monkeypatch.setattr(sft, "_read", s)
    monkeypatch.setattr(sft, "_build", lambda n, raw=None: types.SimpleNamespace(cols=raw))
    monkeypatch.setattr(sft, "registered", lambda refresh=False: {name: {}})
    monkeypatch.setattr(sft, "_EX", {})
    monkeypatch.setattr(sft, "_CHK", {})
    first = sft.explorer(name)
    older(sft.COL_CHECK_S + 1)
    s.t["R.A"], s.cols = "v2", ["X", "Y", "Z"]
    sft._col_check(name, first)
    assert len(sft.explorer(name).cols) == 3


def test_the_version_is_as_old_as_the_answer_not_as_the_hearing():
    s = Snow(A="v1")
    meta.changed(["R.A"], 300, s)
    older(250)
    assert fc._live_sig(s, "V2RETAIL.R.A", [], 3) == {"R.A": "v1"}
    assert time.time() - fc._SIG[fc._slug("V2RETAIL.R.A")]["at"] >= 250


def test_a_copy_that_is_up_to_date_costs_no_query_of_its_own(monkeypatch, tmp_path):
    monkeypatch.setattr(fc, "_dir", lambda: tmp_path)
    s = Snow(A="v1", B="v1")
    for n in "AB":
        (tmp_path / f"{n}.duckdb").write_text("")
        (tmp_path / f"{fc._slug('V2RETAIL.R.' + n)}.json").write_text(json.dumps({"file": f"{n}.duckdb", "sig": {"R." + n: "v1"}}))
        meta.changed(["R." + n], 300, s)
    older(100)
    s.asked.clear()
    ex = types.SimpleNamespace(fast_spec={"area": None, "cols": set()})
    for n in "AB":
        assert fc.build(ex, "V2RETAIL.R." + n, s, None)["up_to_date"]
    assert s.asked == [["R.A", "R.B"]]
    s.t["R.A"], s.asked[:] = "v2", []
    older(100)
    monkeypatch.setattr(fc, "_say", lambda *a: (_ for _ in ()).throw(RuntimeError("a new copy")))
    with pytest.raises(RuntimeError, match="a new copy"):
        fc.build(ex, "V2RETAIL.R.A", s, None)
    assert s.asked == [["R.A", "R.B"], ["R.A"]]   # changed: asked by itself before anything is downloaded


PROC = """
import sys, time
from pulse import db
from pulse.modules import mis_sf_meta as meta
def read(q, p=None):
    print("ASKED", flush=True); time.sleep(1.5)
    return [], [(f"{a}.{b}", "v1", 60, "BASE TABLE") for a, b in zip(p[::2], p[1::2])]
assert meta.changed(["R.A", "R.B"], 300, read)[0]["R.B"][0] == "v1"
print("DONE"); db.close_pool()
"""


def test_separate_processes_ask_one_time():
    ps = [subprocess.Popen([sys.executable, "-c", PROC], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(4)]
    out = [p.communicate(timeout=60) for p in ps]
    assert all("DONE" in o for o, _e in out), out
    assert sum(o.count("ASKED") for o, _e in out) == 1
