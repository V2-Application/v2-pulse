"""Row access (pulse/modules/mis_row_access.py): which rows a person sees, run as real SQL on DuckDB - no Snowflake.
Run: python -m pytest tests/modules/mis-lib-access"""
import pathlib
import sys
import time
from types import SimpleNamespace as NS

import duckdb

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
from fastapi import HTTPException   # noqa: E402

from pulse.modules import mis_explorer_engine as E, mis_lib_access as A, mis_preset_library as L, mis_row_access as R   # noqa: E402

STORE = {"cols": ["ST_CD", "ST_NM", "STATE", "ZONE"], "raw": ["HD22", "HD23", "HP01", "HP02"],
         "rows": [["HD22", "ROHINI", "DELHI", "NORTH"], ["HD23", "TWIN", "DELHI", "NORTH"], ["HP01", "MOGA", "PUNJAB", "NORTH"], ["HP02", "TWIN", "PUNJAB", "NORTH"]]}
PROD = {"cols": ["MAJ_CAT", "SEG"], "raw": ["M_JEANS", "L_KURTI", "TOYS"], "rows": [["M_JEANS", "APP"], ["L_KURTI", "APP"], ["TOYS", "GM"]]}
ROWS = [(s, m, g) for s in ("HD22", "HD23", "HP01", "HP02") for m in ("M_JEANS", "TOYS", "FA_X") for g in ("G1", "G2")]


def who(code, *roles):
    return NS(emp_code=code, roles=["EMPLOYEE", *roles], can=lambda p: True)


def world(monkeypatch, rules):
    now = time.time()
    R._M.update(val={"store": STORE, "product": PROD}, at=now, busy=False)
    R._R.update(val=rules, at=now, busy=False)
    A._C.update(val={}, at=now, busy=False)
    R.NOW.set(None)


def rep(cols="ST_CD MAJ_CAT GRID", prefix="/x"):
    cols = cols.split()
    return NS(prefix=prefix, meta_fn=lambda r: {"cat": {"cols": {c: 1 for c in cols}}}, levels={"GRID": ("Grid", "GRID", None)})


def seen(ctx, ex, sql_cols="ST_CD, MAJ_CAT, GRID"):
    """The rows of ROWS this person gets, or "closed"."""
    try:
        R.bind(ctx, ex)
    except HTTPException as e:
        assert e.status_code == 403
        return "closed"
    q, p, _sig = R.NOW.get() or ("1 = 1", [], "")
    c = duckdb.connect()
    c.execute("CREATE MACRO TO_VARCHAR(x) AS CAST(x AS VARCHAR)")
    names = [x.strip() for x in sql_cols.split(",")]
    c.execute(f"CREATE TABLE t ({', '.join(n + ' VARCHAR' for n in names)})")
    c.executemany("INSERT INTO t VALUES (?, ?, ?)", [list(r) for r in ROWS])
    return set(c.execute(f"SELECT * FROM t WHERE {q.replace('%s', '?')}", p).fetchall())


U = ("USER", "V1")


def test_no_rule_and_the_panel_see_every_row(monkeypatch):
    world(monkeypatch, {("USER", "RTNR63"): {"store": {"ST_CD": ["HD22"]}}})
    assert seen(who("V1"), rep()) == set(ROWS) and seen(who("RTNR63"), rep()) == set(ROWS)


def test_state_and_majcat_both_count(monkeypatch):
    world(monkeypatch, {U: {"store": {"STATE": ["DELHI"]}, "product": {"MAJ_CAT": ["M_JEANS"]}}})
    assert seen(who("V1"), rep()) == {r for r in ROWS if r[0] in ("HD22", "HD23") and r[1] == "M_JEANS"}


def test_majcat_outside_the_master_and_seg_by_the_master(monkeypatch):
    world(monkeypatch, {U: {"product": {"MAJ_CAT": ["FA_X"]}}})
    assert {r[1] for r in seen(who("V1"), rep())} == {"FA_X"}
    world(monkeypatch, {U: {"product": {"SEG": ["APP"]}}})
    assert {r[1] for r in seen(who("V1"), rep())} == {"M_JEANS"}


def test_other_column_names(monkeypatch):
    world(monkeypatch, {U: {"store": {"ST_CD": ["HP01"]}, "product": {"SEG": ["GM"]}}})
    assert {r[:2] for r in seen(who("V1"), rep("STORE_CODE MJ GRID"), "STORE_CODE, MJ, GRID")} == {("HP01", "TOYS")}


def test_a_store_name_two_stores_share_opens_neither(monkeypatch):
    world(monkeypatch, {U: {"store": {"ST_CD": ["HD22", "HD23"]}}})
    R.bind(who("V1"), rep("ST_NM"))
    assert R.NOW.get()[1] == ["HD22", "HD23", "ROHINI"]        # TWIN is also HP02


def test_report_without_the_column_is_closed_unless_shown(monkeypatch):
    world(monkeypatch, {U: {"store": {"ST_CD": ["HD22"]}, "other": "block"}})
    assert seen(who("V1"), rep("MAJ_CAT GRID")) == "closed"
    world(monkeypatch, {U: {"store": {"ST_CD": ["HD22"]}, "other": "show"}})
    assert seen(who("V1"), rep("MAJ_CAT GRID")) == set(ROWS)


def test_report_column_rule_counts_in_that_report_only(monkeypatch):
    world(monkeypatch, {U: {"grid": [{"api": "/x", "level": "GRID", "values": ["G1"]}]}})
    assert {r[2] for r in seen(who("V1"), rep())} == {"G1"} and seen(who("V1"), rep(prefix="/y")) == set(ROWS)
    assert seen(who("V1"), rep("ST_CD MAJ_CAT")) == "closed"   # the column was taken out of the report


def test_roles_add_up_and_the_employee_rule_replaces_them(monkeypatch):
    two = {("ROLE", "A"): {"store": {"ST_CD": ["HD22"]}}, ("ROLE", "B"): {"store": {"ST_CD": ["HP01"]}, "product": {"MAJ_CAT": ["TOYS"]}}}
    world(monkeypatch, two)
    assert {r[:2] for r in seen(who("V1", "A", "B"), rep())} == {("HD22", "M_JEANS"), ("HD22", "TOYS"), ("HD22", "FA_X"), ("HP01", "TOYS")}
    world(monkeypatch, {**two, U: {"store": {"ST_CD": ["HD23"]}}})
    assert {r[0] for r in seen(who("V1", "A", "B"), rep())} == {"HD23"}
    world(monkeypatch, {**two, U: {"all": True}})
    assert seen(who("V1", "A", "B"), rep()) == set(ROWS)


def test_engine_filter_and_cache_key_carry_the_rows(monkeypatch):
    ex = NS(levels={}, prefix="/x", key="x", pick=None)
    m = {"ready": {"build_id": 1}}
    try:
        free = E.Explorer._where(ex, [], {})
        key = E.Explorer._ck(ex, "rows", m, {})
        R.NOW.set(("(ST_CD IN (%s))", ["HD22"], "sig1"))
        conds, params = E.Explorer._where(ex, [], {})
        assert free == ([], []) and conds == ["(ST_CD IN (%s))"] and params == ["HD22"]
        assert "rows:sig1" in E.Explorer._ck(ex, "rows", m, {}) != key
    finally:
        R.NOW.set(None)


def test_pages_that_cannot_be_limited_are_closed(monkeypatch):
    def ok(path="/api/v1/mis/plan360/x"):
        try:
            R.only_full(NS(url=NS(path=path)), who("V1"))
            return True
        except HTTPException:
            return False
    world(monkeypatch, {})
    assert ok()
    world(monkeypatch, {U: {"store": {"ST_CD": ["HD22"]}, "other": "block"}})
    assert not ok()
    world(monkeypatch, {U: {"grid": [{"api": "/api/v1/mis/tna", "level": "G", "values": ["1"]}]}})
    assert ok() and not ok("/api/v1/mis/tna/summary")


def test_clean_groups_case_and_refuses_unknown_columns(monkeypatch):
    world(monkeypatch, {})
    assert R._clean(R.Rule(store={"STATE": [" Punjab", "PUNJAB"]}))["store"] == {"STATE": ["PUNJAB"]}
    for bad in (R.Rule(store={"NOPE": ["1"]}), R.Rule(store={"STATE": []}), R.Rule()):
        try:
            R._clean(bad)
            raise AssertionError("must be refused")
        except HTTPException as e:
            assert e.status_code == 422
