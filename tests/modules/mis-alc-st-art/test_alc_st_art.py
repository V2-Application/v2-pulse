"""ALC-ST-GEN-CLR- and ALC-ST-VAR-ART-REPORT (pulse/modules/mis_alc_st_art.py): the Excels' columns, one row per key, repeated figures counted once,
the newest session in the fast copy only. No database."""
import re

import pytest

from pulse.modules import mis_alc_st_art as a
from pulse.modules import mis_explorer_engine as eng
from pulse.modules import mis_fast_copy as fast
from pulse.modules import mis_sf_table as sft
from pulse.modules.mis_explorer_engine import Explorer

NEW, OLD = "20261230_180432_585", "20261229_193139_474"
BOTH = pytest.mark.parametrize("name", [a.GEN_CLR, a.VAR_ART])


def vals(name):
    return [c for c in a.columns(name) if not c[2].startswith("_d_")]


def need(name):
    return set().union(*(set(re.findall(r"\bCAH_\w+", c[5])) for c in vals(name)))


def explorer(name, asked):
    def read(sql, params=None):
        asked.append(sql)
        if "INFORMATION_SCHEMA" in sql:
            return ["T"], [("2026-12-31 05:09:54 -0800",)]
        if "COUNT(*) FROM " + a.BASE[name] in sql:
            return ["S", "D", "N"], [(NEW, None, 5), (OLD, None, 4)]
        return ["A"], [(1,)]
    ex = next(r for r in a.REPORTS if r.NAME == name).build(read, None, None, "/x", "V2RETAIL.PULSE.CFG")
    eng.REGISTRY.remove(ex)
    return ex


@BOTH
def test_every_excel_column_but_the_separators(name):
    cs = a.columns(name)
    last, thin = (147, {"Z", "BI", "BX", "CM", "DB", "DQ", "EF"}) if name == a.GEN_CLR else (54, {"X", "AW"})
    assert [c[0] for c in cs] == [a.xl(i) for i in range(1, last + 1) if a.xl(i) not in thin]
    assert len({c[2] for c in cs}) == len(cs)
    assert {c[2][3:] for c in cs if c[2].startswith("_d_")} == set(a.LEVELS[name]) - {"ARS_SESSION", "REPORT_DATE"}


@BOTH
def test_every_sql_uses_known_helpers_and_only_the_joins_it_needs(name):
    ex = a.exprs(name)
    assert need(name) <= set(ex)
    few, every = a.from_sql(name, {"CAH_ALC"}), a.from_sql(name, need(name))
    joins = ["kh", "ka"] + ([b[0] for b in a.BLOCKS] if name == a.GEN_CLR else ["kc"])
    for j in joins:
        assert f") {j} ON" not in few and f") {j} ON" in every
    for text in (few, every):
        assert text.count("(") == text.count(")")


def test_a_repeated_source_row_is_read_once():
    text = a.from_sql(a.GEN_CLR, {"CAH_ALC"})
    assert "QUALIFY ROW_NUMBER() OVER (PARTITION BY SESSION_ID, ST_CD, MAJ_CAT, GEN_ART, CLR, NVL(" in text and "OPT_MBQ) DESC NULLS LAST" in text


def test_a_figure_of_the_maj_cat_or_of_the_dc_is_counted_once():
    sql = {c[2]: c[5] for c in vals(a.GEN_CLR)}
    for c in ["CA_OP", "CA_EXTRA", "CA_ATTL", "CA_HALL", "CA_CHK"] + [f"CA_{b[0].upper()}_{v}" for b in a.BLOCKS for v in ("D", "M", "Q", "SH", "AE", "X")]:
        assert sql[c].count("SUM(DISTINCT ") == 2 and "SUM" not in Explorer._rowify(sql[c]), c
    assert sql["CA_ALC"] == "SUM(CAH_ALC)" and "CAH_KR_K" in sql["CA_CHK"]
    assert "CAH_KC" in {c[2]: c[5] for c in vals(a.VAR_ART)}["CA_GMBQ"]


def test_fill_rate_before_reads_the_stock_before():
    sql = {c[2]: c[5] for c in vals(a.VAR_ART)}
    assert "CAH_BEF" in sql["CA_FRB"] and "CAH_AFT" in sql["CA_FRA"]


@BOTH
def test_a_picked_session_goes_into_every_part(name, monkeypatch):
    monkeypatch.setattr(fast, "enabled", lambda n: False)
    asked = []
    ex = explorer(name, asked)
    m = ex.meta_fn(False)
    assert ex.pick["default"] == NEW and ex.pick["follow"]
    src = ex.source(m["ready"], [c[2] for c in vals(name)])
    ex.read(f"SELECT 1 FROM {src} WHERE TO_VARCHAR(ARS_SESSION) IN (%s)", [OLD])
    assert "MAX(SESSION_ID)" not in asked[-1] and asked[-1].count(f"IN ('{OLD}')") == src.count(a.NEWEST[name]) > 3
    ex.read(f"SELECT 1 FROM {src} WHERE ARS_SESSION = %s", [OLD])   # how the page asks for one session
    assert "MAX(SESSION_ID)" not in asked[-1] and f"IN ('{OLD}')" in asked[-1]
    ex.read(f"SELECT 1 FROM {src}")
    assert a.NEWEST[name] in asked[-1]   # never all the sessions: 65 crore rows


@BOTH
def test_the_copy_holds_and_answers_the_newest_session_only(name, monkeypatch, tmp_path):
    import duckdb
    ex = explorer(name, [])
    text, hs, plan = ex.copy_wide(None)
    assert ex.fast_spec["apart"] == ({"CAH_KA", "CAH_KH"} | {f"CAH_{b[0].upper()}_K" for b in a.BLOCKS} if name == a.GEN_CLR else {"CAH_KA", "CAH_KH", "CAH_KC"})
    assert f"IN ('{NEW}')" in text and "MAX(SESSION_ID)" not in text and hs == need(name) and not plan
    conn = duckdb.connect()
    conn.execute(f"CREATE TABLE {fast.T} AS SELECT '{NEW}' AS ARS_SESSION")
    info = {"file": name + str(tmp_path), "sig": "s", "wide": sorted(hs), "plan": [], "build_id": str(ex.meta_fn(False)["ready"]["build_id"]), "stamps": [], "trimmed": [], "area": False}
    monkeypatch.setattr(fast, "enabled", lambda n: True)
    monkeypatch.setattr(fast, "_current", lambda n: {"info": info, "conn": conn})
    monkeypatch.setattr(fast, "_live_sig", lambda *x: "s")
    q = f"SELECT COUNT(*) FROM {name} WHERE TO_VARCHAR(ARS_SESSION) IN (%s)"
    assert fast.check(ex, name, None, q, [NEW])
    with pytest.raises(fast.Miss, match="session"):
        fast.check(ex, name, None, q, [OLD])
    with pytest.raises(fast.Miss, match="session"):
        fast.check(ex, name, None, f"SELECT COUNT(*) FROM {name} WHERE ARS_SESSION = %s", [OLD])
    for c in vals(name):
        for sql in (c[5], Explorer._rowify(c[5])):
            assert fast.translate(f"SELECT {sql} AS A FROM {name}", [], ex.fast_spec, info), c[2]


ONCE = "SUM(DISTINCT CAST(K{0} AS BIGINT) * 1000 + V{0}) - SUM(DISTINCT CASE WHEN V{0} IS NULL THEN NULL ELSE K{0} * 1000 END)".format
SEL = f"COUNT(*) AS N, SUM(Q) AS Q, {ONCE(1)} AS A, 100 * ({ONCE(2)}) / NULLIF({ONCE(1)}, 0) AS B"
KEY = "COALESCE(NULLIF(CAST(G AS VARCHAR), ''), '(blank)')"


@pytest.mark.parametrize("q, params, apart", [
    (f"SELECT {SEL} FROM {fast.T}", [], True),
    (f"WITH g AS (SELECT 0 AS D, {SEL} FROM {fast.T} WHERE Q > ?) SELECT * FROM g", [1], True),
    (f"SELECT G, {SEL} FROM {fast.T} WHERE Q > ? GROUP BY G", [1], True),
    (f"SELECT *, COUNT(*) OVER () AS _N FROM (SELECT G, H, MAX(Q) AS M, {SEL} FROM {fast.T} WHERE Q > ? GROUP BY G, H) WHERE N > ? ORDER BY 1, 2 LIMIT 9 OFFSET 0", [1, 0], True),
    (f"WITH g0 AS (SELECT 1 AS D, {KEY} AS K0, NULL AS L0, {SEL} FROM {fast.T} WHERE H IN (?, ?) GROUP BY {KEY}), g AS (SELECT * FROM g0) SELECT * FROM g WHERE N > ? LIMIT 20001", ["x", "y", 0], True),
    (f"WITH g0 AS (SELECT GROUPING({KEY}) AS G, {KEY} AS K, {SEL} FROM {fast.T} GROUP BY GROUPING SETS (({KEY}), ())) SELECT * FROM g0", [], True),
    (f"SELECT {SEL} FROM {fast.T} WHERE Q > ? AND (G) IN (SELECT G FROM (SELECT G, Q FROM {fast.T} WHERE H = ?) WHERE Q > ?)", [0, "x", 1], True),
    (f"SELECT G, SUM(Q) AS Q FROM {fast.T} GROUP BY G", [], False)])
@pytest.mark.parametrize("ids", [(), ("K1", "K2")])
def test_figures_counted_once_are_worked_out_apart_with_the_same_answer(q, params, apart, ids):
    import duckdb
    c = duckdb.connect()
    c.execute(f"""CREATE TABLE {fast.T} AS SELECT * FROM (VALUES ('a', 'x', 1, 1, 5, 1, 7), ('a', 'x', 2, 1, 5, 2, 9), ('a', 'y', 3, 2, 6, 1, 7), ('b', 'y', 4, 2, 6, 3, NULL),
        (NULL, 'x', 5, 3, NULL, 1, 7), ('', 'y', 6, 3, NULL, 4, 2)) t(G, H, Q, K1, V1, K2, V2)""")
    got, p = fast._apart(q, params, ["G", "H", "Q", "K1", "V1", "K2", "V2"], ids)
    assert (got != q) is apart and got.count("?") == len(p)
    a1, a2 = c.execute(q, params), None
    names, rows = [d[0] for d in a1.description], sorted(a1.fetchall(), key=str)
    a2 = c.execute(got, p)
    assert [d[0] for d in a2.description] == names and sorted(a2.fetchall(), key=str) == rows and rows


def test_the_picked_session_is_found_in_every_query_of_the_page():
    from pulse.modules.mis_alc_co_art import picked
    for f in ("ARS_SESSION = %s", "TO_VARCHAR(ARS_SESSION) IN (%s)"):
        assert picked(f"SELECT * FROM (SELECT A FROM T WHERE {f}) ORDER BY A LIMIT 5", [OLD]) == [OLD]   # ORDER is not OR
        assert picked(f"SELECT A FROM T WHERE ({f} OR B = 1)", [OLD]) is None and picked(f"SELECT A FROM T WHERE NOT {f}", [OLD]) is None


@BOTH
def test_registered(name):
    assert sft.STACKED[name].NAME == name and name in fast.VIRTUAL and sft.OWN[name]["type"] == "Report"


@BOTH
def test_extra_msa_is_the_ledgers_remaining_stock(name):
    """A DC short of an article is served from the other one: OP less the DC's own stores' allocation went below 0 (31-Dec-2026)."""
    sql = a.from_sql(name, need(name))
    assert a.LEDGER[name] in sql and "REM_MSA_Q" in sql
    assert a.exprs(name)["CAH_EXTRA"] == "(NVL(l.R, GREATEST(ka.EXTRA, 0)))::FLOAT"
    raw = sql.count(a._n("b.EXTRA_MSA_QTY"))
    assert raw and raw == sql.count(f"NVL(l.R, GREATEST({a._n('b.EXTRA_MSA_QTY')}, 0))")   # the run table's figure only as the fallback
    asked = []
    assert a.LEDGER[name] in explorer(name, asked).fast_spec["more"]   # a new ledger = a new copy
