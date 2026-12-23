"""REPORTING snapshot column families (pulse/modules/mis_ref_tables.py) - no database.
Run: python -m pytest tests/modules/mis-ref-tables"""
import datetime
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))

from pulse.modules import mis_ref_tables as ref   # noqa: E402
from pulse.modules.mis_explorer_engine import Explorer   # noqa: E402

DC, ST, DCGC = ref.DC_MJ_TR, ref.ST_MJ_TR, ref.DC_MJ_GEN_CLR_TR


def _ok(q, p=None):
    if "INFORMATION_SCHEMA" in q:      # columns not known: the families stay as specified
        return [], []
    return [], [(datetime.date(2026, 12, 16), "ts")]


def _ex(cols, read=_ok):
    for t in ref.TABLES:
        t._st.update(at=0.0, ok=False, val=None)
    c = {"id": "A", "label": "A", "fmt": "v", "sql": "SUM(A)"}
    cat = {"groups": [{"group": "Sale", "cols": [c]}], "byId": {"A": c}, "cols": cols}
    m = {"ready": {"build_id": 1, "as_of": "2026-12-15"}, "latest": None, "history": [], "cat": cat}
    return Explorer(key="t", prefix="/t", name="T", read=read, connect=None, meta=lambda refresh=False: m, source=lambda r: "SRC",
                    source_label="", levels={}, presets={}, cfg_table="X", default_cols=["A"], tile_sql={}, grain=[cols[0]],
                    first_dims=[], search=[], rank_sql="1", sort_re="^A$", file_stem="T", unique_grain=True)


def _keys(m):
    return [t.key for t, _on, _st in m.get("_ref") or ()]


def test_catalogue():
    for t, n in ((DC, 486), (ST, 417)):
        ids = [c["id"] for _g, cols in t.groups for c in cols]
        assert len(ids) == len(set(ids)) == n and all(re.match(r"^[A-Za-z0-9_]{1,80}$", i) for i in ids)
    assert not set(DC.by_id) & set(ST.by_id)


def test_families_follow_the_key_columns():
    assert _keys(_ex(["MAJ_CAT", "ST_CD"]).meta_fn(False)) == ["dcmjtr", "stmjtr"]
    assert _keys(_ex(["MAJ_CAT"]).meta_fn(False)) == ["dcmjtr"]
    assert _keys(_ex(["ST_CD"]).meta_fn(False)) == []
    gc = ["MAJ_CAT", "GEN_ART_NUMBER", "NEW_COLOR_CODE"]
    assert _keys(_ex(gc).meta_fn(False)) == ["dcmjtr", "dcgctr"]
    assert _keys(_ex(gc + ["ST_CD"]).meta_fn(False)) == ["dcmjtr", "stmjtr", "stgctr", "dcgctr"]
    assert DCGC.id_prefix == "K__DCGCTR__" and len(DCGC.by_id) == 40
    assert ref.key_col("MJ", {"cols": ["C04"]}, {"C04": ("MAJ CAT", "C04", None)}) == "C04"
    assert ref.key_col("ST", {"cols": ["C01"]}, {"C01": ("ST-CD", "C01", None)}) == "C01"
    assert ref.key_col("MJ", {"cols": ["C04"]}, {"C04": ("MJ STATUS", "C04", None)}) is None


def test_joined_only_when_used():
    ex = _ex(["MAJ_CAT", "ST_CD", "A"])
    m = ex.meta_fn(False)
    assert ex.meta_fn(False) is m and len(ex._meta_raw()["cat"]["groups"]) == 1
    a, b = DC.id_prefix + "D0_SALE_V", ST.id_prefix + "D0_SALE_V"
    assert "REPORTING" not in ex.src_for(m, ["A"])
    assert DC.table in ex.src_for(m, [a]) and ST.table not in ex.src_for(m, [a])
    both = ex.src_for(m, [a, b])
    assert DC.table in both and ST.table in both
    assert "DISTINCT" not in ex._rowify(m["cat"]["byId"][b]["sql"])


def test_psf_pct_needs_both_tables():
    gc = ["MAJ_CAT", "GEN_ART", "NEW_COLOR_CODE"]                # DC Generic calls its key GEN_ART
    ex = _ex(gc)
    m = ex.meta_fn(False)
    i = DCGC.id_prefix + "L7D_AVG_GP_PSF_PCT"
    assert _keys(m) == ["dcmjtr", "dcgctr"] and len(DCGC.pct()) == 8 and i in m["cat"]["byId"]
    src = ex.src_for(m, [i])
    assert DC.table + " " in src and DCGC.table + " " in src
    assert DCGC.pct({"dcgctr"}) == {} and not DC.pct()           # maj-cat table not readable: no % columns
    one = ref.one_key([m["cat"]["byId"][i]["sql"]], m, gc)
    assert "DISTINCT" not in one[0]


def test_left_out_without_grant():
    def denied(q, p=None):
        raise RuntimeError("not authorized")
    m = _ex(["MAJ_CAT", "ST_CD"], denied).meta_fn(False)
    assert not m.get("_ref") and len(m["cat"]["groups"]) == 1


def test_max_when_a_row_is_one_key():
    m = {"_ref": [(DC, {"MJ": "MJ"}, {}), (ST, {"MJ": "MJ", "ST": "ST"}, {})]}
    d, s = DC.by_id[DC.id_prefix + "D0_SALE_V"]["sql"], ST.by_id[ST.id_prefix + "D0_SALE_V"]["sql"]
    assert "DISTINCT" not in "".join(ref.one_key([d, s], m, ["ST", "MJ"]))
    assert "DISTINCT" not in "".join(ref.one_key([d, s], m, ["ST", "ART"], ["MJ"]))
    assert ref.one_key([s], m, ["MJ"], ["ST"]) == [s]        # a store only shown: the row may span stores
    assert ref.one_key([d, s], m, ["ST"]) == [d, s]


def test_day_str_uses_total_stock():
    for t in (DC, ST):      # the tables with day-wise columns
        used = [t.parts[p][1] for p in t.by_id[t.id_prefix + "D0_STR_K"]["ref"]]
        assert '"D0 TOTAL-STK-V"' in used and '"D0 0001-STK-V"' not in used
