"""ALC-CO-ART-REPORT (pulse/modules/mis_alc_co_art.py): the Excel's columns, one row per key, the session picked in every part. No database."""
import re

from pulse.modules import mis_alc_co_art as a
from pulse.modules import mis_fast_copy as fast
from pulse.modules import mis_sf_table as sft
from pulse.modules.mis_explorer_engine import Explorer

S = "20261229_193139_474"
VALS = [c for c in a.columns() if not c[2].startswith("_d_")]


def _idx(xl):
    n = 0
    for ch in xl:
        n = n * 26 + ord(ch) - 64
    return n


def test_excel_order_and_ids():
    at = [_idx(c[0]) for c in a.columns()]
    assert at == sorted(at) and len(set(at)) == len(at) == 94 and len({c[2] for c in a.columns()}) == 94
    assert not {c[0] for c in a.columns()} & {"O", "Z", "AF", "AV", "BA", "BF", "BK", "CK", "CQ", "CT"}
    assert {c[2][3:] for c in a.columns() if c[2].startswith("_d_")} <= set(a.LEVELS)


def test_every_sql_is_an_aggregate_of_known_helpers():
    ex = a.exprs()
    for _x, _b, cid, _l, _f, sql, tip in VALS:
        assert a.helpers(sql) <= set(ex), cid
        depth, inside, outside = 0, [], ""   # the text outside every SUM( ) / MAX( ) / COUNT( )
        for i, ch in enumerate(sql):
            if ch == "(":
                depth += 1
                if re.search(r"\b(SUM|MAX|COUNT)$", sql[:i]):
                    inside.append(depth)
            outside += "" if inside else ch
            if ch == ")":
                if inside and inside[-1] == depth:
                    inside.pop()
                depth -= 1
        assert not a.helpers(outside), (cid, sql)
        assert a.helpers(sql) or "no source yet" in tip, cid


def test_alc_q_is_ars_st_var_art_and_a_dc_is_opening_less_remaining():
    ex = a.exprs()
    assert ex["CAH_ALC"] == "(v.ALC)::FLOAT" and f"FROM {a.VAR} WHERE" in a.from_sql({"CAH_ALC"})
    assert "m.F_OP" in ex["CAH_F_ALC"] and "m.F_REM" in ex["CAH_F_ALC"]
    unused = "C_BL C_BM C_BS C_BV C_BX C_CA C_CF C_CK".split()   # 0 in some sessions of the nightly sheet
    assert not [c for c in unused if re.search(rf"\b{c}\b", a.from_sql(set(ex)))]


def test_joins_only_what_is_shown():
    few, every = a.from_sql({"CAH_TD"}), a.from_sql(set(a.exprs()))
    assert ") s ON" not in few and ") r ON" not in few and ") m ON" not in few
    assert all(x in every for x in (") s ON", ") r ON", ") m ON"))
    assert a.from_sql(set()).count("(") == a.from_sql(set()).count(")")


def test_a_maj_cat_figure_is_counted_once():
    sql = {c[2]: c[5] for c in VALS}
    for c in ("CA_SCH", "CA_SHORT", "CA_CNT"):
        assert sql[c].count("SUM(DISTINCT ") == 2 and "SUM" not in Explorer._rowify(sql[c])


def test_picked():
    assert a.picked("x WHERE TO_VARCHAR(ARS_SESSION) IN (%s) AND b", [S]) == [S]
    assert a.picked("a = %s AND TO_VARCHAR(ARS_SESSION) IN (%s, %s)", ["z", S, S]) == [S, S]
    assert a.picked("TO_VARCHAR(ARS_SESSION) IN (%s)", ["1') OR 1=1 --"]) is None
    assert a.picked("NOT TO_VARCHAR(ARS_SESSION) IN (%s)", [S]) is None
    assert a.picked("SELECT 1", []) is None


def _explorer(asked):
    def read(sql, params=None):
        asked.append(sql)
        if "INFORMATION_SCHEMA" in sql:
            return ["T"], [("2026-12-29 23:40:31 -0800",)]
        if "MAX(REPORT_DATE), COUNT(*)" in sql:
            return ["S", "D", "N"], [(S, None, 5), ("20261228_181502_467", None, 4)]
        return ["A"], [(1,)]
    ex = a.build(read, None, None, "/x", "V2RETAIL.PULSE.CFG")
    from pulse.modules import mis_explorer_engine as eng
    eng.REGISTRY.remove(ex)
    return ex


def test_latest_session_is_picked_and_goes_into_every_part(monkeypatch):
    monkeypatch.setattr(fast, "enabled", lambda n: False)
    asked = []
    ex = _explorer(asked)
    m = ex.meta_fn(False)
    assert ex.pick["default"] == S and ex.pick["follow"] and ex.pick["options"][0]["label"].startswith("28-Dec-2026")
    src = ex.source(m["ready"], ["CA_ALC", "CA_SHORT"])
    ex.read(f"SELECT 1 FROM {src} WHERE TO_VARCHAR(ARS_SESSION) IN (%s)", [S])
    assert a.ALL_SESSIONS not in asked[-1] and asked[-1].count(f"IN ('{S}')") == src.count(a.ALL_SESSIONS)
    ex.read(f"SELECT 1 FROM {src}")
    assert a.ALL_SESSIONS in asked[-1]


def test_the_fast_copy_can_answer_every_column():
    ex = _explorer([])
    wide, hs, plan = ex.copy_wide(None)
    assert hs == set().union(*(a.helpers(c[5]) for c in VALS)) and not plan and wide.startswith("(SELECT")
    info = {"stamps": [], "trimmed": [], "area": False}
    for c in VALS:
        for sql in (c[5], Explorer._rowify(c[5])):
            assert fast.translate(f"SELECT {sql} AS A FROM {a.NAME}", [], ex.fast_spec, info), c[2]


def test_registered_as_a_report():
    assert sft.STACKED[a.NAME] is a and a.NAME in fast.VIRTUAL and sft.OWN[a.NAME]["type"] == "Report"
