"""The allocation layout ST-MJ (mis_alc_template) and the fast copy of the gap report's view. No database: SQL text and rules only."""
import re

import pytest

from pulse.modules import mis_alc_explorers as alcx
from pulse.modules import mis_alc_template as a
from pulse.modules import mis_fast_copy as fast
from pulse.modules.mis_explorer_engine import Explorer

BOTH = pytest.mark.parametrize("name", [a.GRID, a.STMJ])


def _idx(xl):
    n = 0
    for ch in xl:
        n = n * 26 + ord(ch) - 64
    return n


@BOTH
def test_excel_order_and_ids(name):
    cs = a.columns(name)
    at = [_idx(c[0]) for c in cs]
    assert at == sorted(at) and len(set(at)) == len(at) == 186
    assert len({c[2] for c in cs}) == len(cs)
    assert not {c[0] for c in cs} & {"E", "S", "AH", "AT", "BX", "DT", "EK", "FJ", "FY", "GN", "GO"}


def test_both_tables_have_the_same_columns():
    pick = lambda n: [(c[0], c[1], c[2], c[3], c[4]) for c in a.columns(n) if not c[2].startswith("_d_")]   # noqa: E731
    assert pick(a.GRID) == pick(a.STMJ)


@BOTH
def test_every_helper_has_an_expression_and_every_sql_is_an_aggregate(name):
    ex = a.exprs(name)
    for _xl, _b, cid, _l, _f, sql, tip in a.columns(name):
        if cid.startswith("_d_"):
            continue
        assert a.helpers(sql) <= set(ex), cid
        outside = re.sub(r"\b(SUM|MAX|COUNT)\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)", "", sql)
        assert not a.helpers(outside), (cid, sql)
        assert a.helpers(sql) or "no source yet" in tip, cid


@BOTH
def test_dc_stock_is_counted_once_and_a_row_shows_its_own(name):
    sql = {c[2]: c[5] for c in a.columns(name)}
    for h in ("MOF", "OOT", "MCT", "OCB", "GF", "GK"):
        assert sql["AL_" + h].count("SUM(DISTINCT ") == 2
        assert "SUM" not in Explorer._rowify(sql["AL_" + h])


@BOTH
def test_joins_only_what_is_shown(name):
    ex = a.exprs(name)
    assert a.with_helpers("T0", set(), name) == "T0"
    assert "JOIN" not in a.with_helpers("T0", {"ALH_MBQ"}, name, ex)
    one = a.with_helpers("T0", {"ALH_BDISP"}, name, ex)
    assert one.count("LEFT JOIN") == 1 and "ALC_GAP_MST_BGT_DISP" in one
    grid = a.with_helpers("T0", {"ALH_S6"}, name, ex)
    assert (a.GRID in grid) == (name == a.STMJ)
    every = a.with_helpers("T0", set(ex), name, ex)
    assert all(t in every for t in a.copy_tables(name))


@BOTH
def test_the_fast_copy_can_answer_every_column(name):
    info = {"stamps": [], "trimmed": [], "area": False}
    spec = {"src": '"X"."Y"', "full": '"X"."Y"'}
    for c in a.columns(name):
        if not c[2].startswith("_d_"):
            for sql in (c[5], Explorer._rowify(c[5])):
                assert fast.translate(f"SELECT {sql} AS A FROM \"X\".\"Y\"", [], spec, info), c[2]


def test_spec_is_for_the_two_tables_only():
    assert a.spec(a.STMJ, a.NEED[a.STMJ]) and not a.spec(a.STMJ, set()) and not a.spec("V2RETAIL.REPORTING.T_ST_MJ", a.NEED[a.STMJ])


def test_gap_report_reads_its_tables_copy(monkeypatch):
    seen, own = [], type("E", (), {"fast_spec": {"src": '"D"."T"'}})()
    ex = type("E", (), {"read": staticmethod(lambda sql, params=None: ("snowflake", sql))})()
    fast.attach_view(ex, "V2RETAIL.PULSE.T", "V2RETAIL.PULSE.V_T", "(SELECT * FROM {table})")
    from pulse.modules import mis_sf_table as sft
    monkeypatch.setattr(sft, "explorer", lambda n: own)
    monkeypatch.setattr(fast, "_answer", lambda e, n, r, sql, p: seen.append(sql) or (["A"], [(1,)]))
    monkeypatch.setattr(fast, "enabled", lambda n: False)
    assert ex.read("SELECT 1 FROM V2RETAIL.PULSE.V_T")[0] == "snowflake" and not seen
    monkeypatch.setattr(fast, "enabled", lambda n: True)
    fast._TL.at = None
    assert ex.read("SELECT 1 FROM V2RETAIL.PULSE.V_T") == (["A"], [(1,)]) and seen == ['SELECT 1 FROM (SELECT * FROM "D"."T")']
    monkeypatch.setattr(fast, "_answer", lambda *x: None)
    assert ex.read("SELECT 1 FROM V2RETAIL.PULSE.V_T") == ("snowflake", "SELECT 1 FROM V2RETAIL.PULSE.V_T")
    assert alcx.EXPLORERS["alc-st-mj-latest"].data_from is fast.answered_by
