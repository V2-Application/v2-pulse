"""Added Snowflake tables (pulse/modules/mis_sf_table.py): totals and column types - no database.
Run: python -m pytest tests/modules/mis-sf-table"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))

from pulse.modules import mis_sf_table as sft   # noqa: E402
from pulse.modules.mis_explorer_engine import split_aggregates   # noqa: E402

NAME = "V2RETAIL.REPORTING.T_X"
TS = "TS_TD__AVG_GP_PSF"
PCT = "TR_TD__AVG_GP_PSF_PCT"
RAW = tuple((c, "TEXT", None) for c in ("ST_CD", "MAJ_CAT")) + (("SNAPSHOT_DATE", "DATE", None),) + tuple(
    (c, "NUMBER", 4) for c in sorted((sft._SQFT_NEED | sft._TS_NEED | {TS, PCT, "SALE_PCT", "TR_TD__AVG_GP_PSF", "S_TD__GM_V"}) - {"ST_CD", "MAJ_CAT", "SNAPSHOT_DATE"}))


def _build(monkeypatch, area=True):
    def read(sql, params=None):
        if sft.ST_MJ_AREA in sql and not area:
            raise RuntimeError("not authorized")
        return [], []
    monkeypatch.setattr(sft, "_read", read)
    ex = sft._build(NAME, RAW)
    try:
        cat = ex._meta_raw()["cat"]
        return ex, cat["byId"], ex.src_for({"ready": {}, "cat": cat}, [TS])
    finally:
        if ex in sft.eng.REGISTRY:
            sft.eng.REGISTRY.remove(ex)


def test_ts_totals_are_weighted_by_area(monkeypatch):
    _ex, by, src = _build(monkeypatch)
    assert "Y_AREA_TD" in by[TS]["sql"] and split_aggregates(by[TS]["sql"])
    assert sft.ST_MJ_AREA in src and "AS Y_AREA_TD" in src


def test_without_the_area_table_the_report_still_opens(monkeypatch):
    _ex, by, src = _build(monkeypatch, area=False)
    assert by[TS]["sql"] == f"SUM({TS}) / NULLIF(COUNT({TS}), 0)"
    assert sft.ST_MJ_AREA not in src and "Y_AREA" not in src


def test_pct_total_is_the_ratio_of_the_two_totals(monkeypatch):
    _ex, by, _src = _build(monkeypatch)
    q = by[PCT]["sql"]
    assert by["TR_TD__AVG_GP_PSF"]["sql"] in q and by[TS]["sql"] in q and split_aggregates(q)
    _ex, by, _src = _build(monkeypatch, area=False)
    assert by[PCT]["sql"] == f"SUM({PCT}) / NULLIF(COUNT({PCT}), 0)"


def test_only_the_psf_pct_columns_are_already_percent(monkeypatch):
    _ex, by, _src = _build(monkeypatch)
    assert by[PCT]["fmt"] == "p" and by["SALE_PCT"]["fmt"] == "num" and by[TS]["fmt"] == "num"
