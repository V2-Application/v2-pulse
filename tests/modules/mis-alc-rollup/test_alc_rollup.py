"""ALC-CO-VAR-ART-, ALC-CO-MJ- and ALC-ST-ONE-REPORT (mis_alc_co_var_art, mis_alc_rollup): columns, FROM, fast copy. No database."""
import re

from pulse.modules import mis_alc_co_art as coart
from pulse.modules import mis_alc_co_var_art as var
from pulse.modules import mis_alc_rollup as r
from pulse.modules import mis_explorer_engine as eng
from pulse.modules import mis_fast_copy as fast
from pulse.modules import mis_sf_table as sft

S = "20261229_193139_474"
CASES = [(var.NAME, var.columns(), var.exprs(), var.LEVELS, lambda need, s=coart.ALL_SESSIONS: var.from_sql(need, None, s), var.build)]
for _m in r.REPORTS:
    CASES.append((_m.NAME, r.columns(_m.NAME), r.exprs(_m.NAME), r.LEVELS[_m.NAME],
                  lambda need, s=coart.ALL_SESSIONS, n=_m.NAME: r.from_sql(n, need, None, s), _m.build))
_vals = lambda cols: [c for c in cols if not c[2].startswith("_d_")]   # noqa: E731


def test_ids_levels_and_helpers():
    for name, cols, ex, levels, _f, _b in CASES:
        ids = [c[2] for c in cols]
        assert len(set(ids)) == len(ids), name
        assert {i[3:] for i in ids if i.startswith("_d_")} <= set(levels), name
        for _x, _bl, cid, _l, _fm, sql, tip in _vals(cols):
            assert coart.helpers(sql) <= set(ex), (name, cid)
            assert coart.helpers(sql) or "no source yet" in tip, (name, cid)
            assert "ALH_" not in sql and "%" not in sql, (name, cid)   # a percent sign would be read as a query parameter
    assert [len(c[1]) for c in CASES] == [96, 145, 139]


def test_from_has_balanced_brackets_and_the_session_everywhere():
    for name, _c, ex, _l, src, _b in CASES:
        for need in (set(), set(ex)):
            q = src(need, f"'{S}'")
            assert q.count("(") == q.count(")") and coart.ALL_SESSIONS not in q, name
        assert "ALC_GAP_MST_ST_FIXTURE" not in src({"CAH_ALC"}) and ") bk ON" not in src({"CAH_ALC"}), name


def test_variant_report_keeps_the_generic_columns():
    ids = [c[2] for c in var.columns()]
    assert [i for i in ids if i not in ("_d_VAR_ART", "_d_SZ")] == [c[2] for c in coart.columns()]
    assert ids[ids.index("_d_GEN_ART") + 1:][:2] == ["_d_VAR_ART", "_d_SZ"]


def test_a_maj_cats_msa_is_taken_once_not_per_store():
    ex = r.exprs(r.CO_MJ)
    assert all(ex["CAH_" + h] == f"MAX(ALH_{h})" for h in ("MOF", "MCF", "MCK", "MCT", "OCT"))
    assert not {"CAH_MCT", "CAH_MOF"} & set(r.exprs(r.ST_ONE))   # a store has no MSA of its own


def test_ptl_total_is_the_ptl_columns_shown():
    for name in (r.CO_MJ, r.ST_ONE):
        shown = {h[4:] for c in r.columns(name) if "PTL qty" in c[6] for h in coart.helpers(c[5])}
        assert set(re.findall(r"ALH_(P_\w+)", r.exprs(name)["CAH_PTL"])) == shown


def test_fast_copy_answers_every_column_and_the_session_is_picked():
    def read(sql, params=None):
        if "INFORMATION_SCHEMA" in sql:
            return ["T"], [("2026-12-29 23:40:31 -0800",)]
        return (["S", "D", "N"], [(S, None, 5)]) if "MAX(REPORT_DATE), COUNT(*)" in sql else (["A"], [(1,)])
    for name, cols, _e, _l, _f, build in CASES:
        ex = build(read, None, None, "/x", "V2RETAIL.PULSE.CFG")
        eng.REGISTRY.remove(ex)
        assert ex.meta_fn(False) and ex.pick["default"] == S
        wide, hs, plan = ex.copy_wide(None)
        assert hs == set().union(*(coart.helpers(c[5]) for c in _vals(cols))) and not plan and wide.startswith("(")
        info = {"stamps": [], "trimmed": [], "area": False}
        for c in _vals(cols):
            for sql in (c[5], eng.Explorer._rowify(c[5])):
                assert fast.translate(f"SELECT {sql} AS A FROM {name}", [], ex.fast_spec, info), (name, c[2])
        assert name in sft.STACKED and name in fast.VIRTUAL
