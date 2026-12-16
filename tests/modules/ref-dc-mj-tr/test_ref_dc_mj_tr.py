"""DC_MJ_TR column family (pulse/modules/mis_ref_dc_mj_tr.py) - no database. Run: python -m pytest tests/modules/ref-dc-mj-tr"""
import datetime
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))

from pulse.modules import mis_ref_dc_mj_tr as ref   # noqa: E402
from pulse.modules.mis_explorer_engine import Explorer   # noqa: E402

ST = {"snap": "2026-12-16", "as_of": "2026-12-15", "sig": "x"}


def _ex(cols, read):
    cat = {"groups": [{"group": "Sale", "cols": [{"id": "A", "label": "A", "fmt": "v", "sql": "SUM(A)"}]}],
           "byId": {"A": {"id": "A", "label": "A", "fmt": "v", "sql": "SUM(A)"}}, "cols": cols}
    m = {"ready": {"build_id": 1, "as_of": "2026-12-15"}, "latest": None, "history": [], "cat": cat}
    return Explorer(key="t", prefix="/t", name="T", read=read, connect=None, meta=lambda refresh=False: m, source=lambda r: "SRC",
                    source_label="", levels={"L": ("Maj-cat" if "MAJ" in cols[0] else "Store", cols[0], None)}, presets={}, cfg_table="X", default_cols=["A"],
                    tile_sql={}, grain=[cols[0]], first_dims=[], search=[], rank_sql="1", sort_re="^A$", file_stem="T", unique_grain=True)


def _reset():
    ref._STATE.update(at=0.0, ok=False, val=None)


def test_catalogue():
    ids = [c["id"] for _g, cols in ref.GROUPS for c in cols]
    assert len(ids) == len(set(ids)) == 486 and all(re.match(r"^[A-Za-z0-9_]{1,80}$", i) for i in ids)


def test_family_added_and_joined():
    _reset()
    ex = _ex(["MAJ_CAT", "A"], lambda q, p=None: ([], [(datetime.date(2026, 12, 16), "ts")]))
    m = ex.meta_fn(False)
    assert m["cat"]["groups"][-1]["src"]["key"] == ref.KEY and m["links"][-1]["as_of"] == "2026-12-15"
    assert len(ex._meta_raw()["cat"]["groups"]) == 1          # the spec's own catalogue is not touched
    assert ex.meta_fn(False) is m                              # cached
    cid = ref.ID_PREFIX + "TD_TTL_SALES_V"
    assert ref.TABLE not in ex.src_for(m, ["A"])               # no cost for reports that do not use it
    assert ref.TABLE in ex.src_for(m, ["A", cid])
    assert "DISTINCT" not in ex._rowify(m["cat"]["byId"][cid]["sql"])


def test_left_out_without_maj_cat_or_grant():
    _reset()
    assert "_ref" not in _ex(["ST_CD"], lambda q, p=None: ([], [(datetime.date(2026, 12, 16), "ts")])).meta_fn(False)

    def denied(q, p=None):
        raise RuntimeError("not authorized")
    _reset()
    m = _ex(["MAJ_CAT"], denied).meta_fn(False)
    assert "_ref" not in m and len(m["cat"]["groups"]) == 1


def test_coded_column_found_by_label():
    assert ref.maj_col({"cols": ["C04"]}, {"C04": ("MAJ CAT", "C04", None)}) == "C04"
    assert ref.maj_col({"cols": ["C04"]}, {"C04": ("MJ STATUS", "C04", None)}) is None


def test_grouped_by_maj_cat_uses_max():
    sql = ref.BY_ID[ref.ID_PREFIX + "D0_SALE_V"]["sql"]
    m = {"_ref": {"mj": "MAJ_CAT"}}
    assert "DISTINCT" not in ref.one_key([sql], m, ["ST_CD", "MAJ_CAT"])[0]
    assert ref.one_key([sql], m, ["ST_CD"]) == [sql] and ref.one_key([sql], {}, ["MAJ_CAT"]) == [sql]
