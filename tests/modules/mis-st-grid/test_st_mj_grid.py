"""ST-MJ-GRID-REPORT (pulse/modules/mis_st_mj_grid.py): ST-GRID-REPORT by maj-cat, from the same rows and the same fast copy."""
import re

from pulse.modules import mis_fast_copy_admin as admin
from pulse.modules import mis_sf_table as sft
from pulse.modules import mis_st_grid as g
from pulse.modules import mis_st_mj_grid as mj
from test_st_grid import DAY, IDS, _safe, _st

PART = ["ST_CD", "SEG", "MAJ_CAT", "GRID"]


def _by(whole="store x maj-cat"):
    return {c["id"]: c for x in g.catalogue(DAY, _st()["all"], whole)[0] for c in x["cols"]}


def test_a_row_is_a_store_maj_cat_grid_value():
    ex, old = mj.build(None, None, _safe, "/x", "CFG"), g.build(None, None, _safe, "/x", "CFG")
    assert ex.grain == mj.GRAIN == PART + ["GRID_VALUE"] and ex.default_cols == IDS and ex.key != old.key
    assert old.grain == ["ST_CD", "SEG", "GRID", "GRID_VALUE"]


def test_contb_is_of_the_store_and_maj_cat_within_each_grid():
    ex, by = mj.build(None, None, _safe, "/x", "CFG"), _by()
    for cid in ("MS_CT_MTD", "GR_ST_RVS"):
        assert re.findall(r"PARTITION BY ([^)]*)", ex._psum_row(by[cid]["sql"], mj.GRAIN)) == [", ".join(PART)]
    # grouped without the maj-cat it is ST-GRID-REPORT's own share
    assert re.findall(r"PARTITION BY ([^)]*)", ex._psum_row(by["MS_CT_MTD"]["sql"], g.GRAIN)) == ["ST_CD, SEG, GRID"]
    assert "store x maj-cat, each grid" in by["MS_CT_MTD"]["tip"] and "store x SEG, each grid" in _by("store x SEG")["MS_CT_MTD"]["tip"]


def test_it_has_a_fast_copy_and_a_switch_of_its_own(monkeypatch):
    ex, old = mj.build(None, None, _safe, "/x", "CFG"), g.build(None, None, _safe, "/x", "CFG")
    assert (ex.fast_spec["src"], old.fast_spec["src"]) == (mj.NAME, g.NAME) and ex.fast_spec["more"] == old.fast_spec["more"]
    assert ex.fast_spec["page"] == (mj.GRAIN, PART) and "count_apart" not in old.fast_spec
    assert (ex.name, old.name) == ("ST-MJ-GRID-REPORT", "ST-GRID-REPORT") and {mj.NAME, g.NAME} <= admin.fast.VIRTUAL
    monkeypatch.setattr(sft, "registered", lambda refresh=False: {})
    monkeypatch.setattr(admin.fast, "reports", lambda: {})
    assert admin._objects()[mj.NAME]["type"] == "Report"
    admin._can_copy("REPORTING.ST_MJ_GRID_REPORT")   # not refused


def test_the_copy_answers_a_page_of_it(monkeypatch):
    """The page as the explorer writes it, answered by its copy."""
    import duckdb
    fc = admin.fast
    ex = mj.build(None, None, _safe, "/x", "CFG")
    sql = (f'SELECT *, COUNT(*) OVER () AS _N FROM (SELECT {", ".join(mj.GRAIN)}, SUM(Q) AS "Q", 100 * SUM(Q) / NULLIF(SUM(SUM(Q)) OVER (PARTITION BY'
           f' {", ".join(PART)}), 0) AS "P" FROM {mj.NAME} GROUP BY {", ".join(mj.GRAIN)}) ORDER BY "ST_CD" ASC NULLS LAST, {", ".join(mj.GRAIN)} LIMIT 200 OFFSET 0')
    c = duckdb.connect()
    c.execute("CREATE TABLE fast_t AS SELECT * FROM (VALUES ('S1','APP','M1','SIZE','L',30.0), ('S1','APP','M1','SIZE','M',10.0), ('S1','APP','M2','SIZE','L',5.0))"
              " t(ST_CD, SEG, MAJ_CAT, GRID, GRID_VALUE, Q)")
    info = {"sig": {"T": "1"}, "build_id": "b", "wide": [], "trimmed": [], "stamps": [], "tz": "UTC", "file": "f1"}
    ex.meta_fn = lambda _r=False: {"ready": {"build_id": "b"}}
    asked = []
    monkeypatch.setattr(fc, "enabled", lambda n: asked.append(n) or True)
    monkeypatch.setattr(fc, "_current", lambda n: {"info": info, "conn": c} if n == mj.NAME else None)
    monkeypatch.setattr(fc, "_live_sig", lambda *a: info["sig"])
    _names, rows = ex.read(sql, [])
    assert [r[2:] for r in rows] == [("M1", "SIZE", "L", 30.0, 75.0, 3), ("M1", "SIZE", "M", 10.0, 25.0, 3), ("M2", "SIZE", "L", 5.0, 100.0, 3)]
    assert set(asked) == {mj.NAME} and ex.data_from()["name"] == "DuckDB"
