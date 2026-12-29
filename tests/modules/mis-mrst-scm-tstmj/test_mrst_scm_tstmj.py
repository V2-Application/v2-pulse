"""The MR-ST NIKHIL layout on REPORTING.T_ST_MJ (pulse/modules/mis_mrst_scm_tstmj.py) - no database.
Run: python -m pytest tests/modules/mis-mrst-scm-tstmj"""
import datetime
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))

from pulse.modules import mis_mrst_scm as scm   # noqa: E402
from pulse.modules import mis_mrst_scm_tstmj as mrst   # noqa: E402
from pulse.modules import mis_sf_table as sft   # noqa: E402

SNAP = {h for cols in scm.JOINS.values() for h in cols} | set(scm.FLOOR)
TEXT = ("ST_CD", "MAJ_CAT", "ST_NM", "SEG", "DIV", "SUB_DIV", "SSN")
RAW = tuple((c, "TEXT", None) for c in TEXT) + (("SNAPSHOT_DATE", "DATE", None),) + tuple(
    (c, "NUMBER", 4) for c in sorted(mrst.NEED - set(TEXT) - {"SNAPSHOT_DATE"}))


CTS = ["MS_CT_" + k for k in ("STK", "MTD", "YTD", "BGT", "DISP")]


def _read(sql, params=None):
    if "MAX(S_MTD__SAL_DAYS)" in sql:
        return [], [(datetime.date(2026, 12, 24), 30)]
    if "INFORMATION_SCHEMA.COLUMNS" in sql:
        return [], [(h,) for h in SNAP]
    return [], []


def _build(monkeypatch, name=mrst.NAME):
    monkeypatch.setattr(sft, "_read", _read)
    ex = sft._build(name, RAW)
    sft.eng.REGISTRY.remove(ex)
    return ex, ex._ready()


def test_every_column_of_the_layout_in_the_same_order(monkeypatch):
    _ex, m = _build(monkeypatch)
    want = [c[2] for c in scm.columns(set(m["cat"]["cols"]), {"as_of": "2026-12-23"}) if not c[2].startswith("_d_")]
    got = [c for c in m["cat"]["byId"] if c.startswith("MS_")]
    at = got.index("MS_CT_STK")
    assert got[at - 1] == "MS_GP_SM_MTD" and got[at:at + 5] == CTS and got[at + 5] == "MS_ASP_STK"   # CONTB% after GM-%, as in the DC report
    assert [c for c in got if c not in CTS and "PGRT" not in c] == want and len(want) > 180
    for k in "VQ":   # PRO GRT right after MSA V02
        assert got[got.index("MS_MSA_" + k) + 1] == "MS_PGRT_" + k
    dims = {c for c, _l in _ex.detail_dims(m["cat"])}
    assert {c for c, _l in mrst.STORE} <= dims


def test_a_row_has_no_aggregate_and_every_helper_it_reads(monkeypatch):
    ex, m = _build(monkeypatch)
    ids = [c for c in m["cat"]["byId"] if c.startswith("MS_")]
    _d, _k, inner, _w, _o, _p = ex._rows_sql(sft.eng.RowsReq(cols=ids), m)
    head = inner.split(" FROM (SELECT", 1)[0]
    assert not re.search(r"\b(SUM|COUNT|AVG)\(", head) and '"W_' not in head
    assert all(f" AS {h}" in inner for h in scm.helpers(head))


def test_joins_only_for_the_columns_that_need_them(monkeypatch):
    ex, m = _build(monkeypatch)
    assert scm.T_SNAP not in ex.src_for(m, ["S_MTD__SALE_V"]) and scm.T_SNAP not in ex.src_for(m, ["MS_STR_L7D"])
    assert "TR_L7D__0001_AVG_STR AS MSH_W_L7D_STR" in ex.src_for(m, ["MS_STR_L7D"])
    assert scm.T_SNAP in ex.src_for(m, ["MS_DEN"])


def test_dc_stock_is_joined_by_maj_cat_and_key_and_a_total_counts_it_once(monkeypatch):
    """29-Dec-2026: every store's row has the company's DC stock; two stores of one maj-cat are not twice the stock."""
    ex, m = _build(monkeypatch)
    assert "T_DC_MJ" not in ex.src_for(m, ["MS_MBQ"]) and f"FROM {mrst.DC_NAME} GROUP BY 1, 2) dc" in ex.src_for(m, ["MS_PGRT_Q"])
    clr = mrst.with_helpers("T", {"MSH_DC_K"}, set(), mrst.exprs(mrst.CLR_NAME, {}), None, mrst.CLR_NAME)
    assert f"FROM {mrst.DC_NAME}_CLR " in clr and "dc.J_FK = NVL(TRIM(b.NEW_COLOR_CODE::VARCHAR), '')" in clr
    assert "NULL::FLOAT AS MSH_DC_K" in mrst.with_helpers("T", {"MSH_DC_K"}, set(), mrst.exprs(mrst.PAT_NAME, {}), None, mrst.PAT_NAME)
    assert all((dc, "*") in mrst.sides(n) for n, dc in mrst.DC_OF.items())   # a fast copy is made again when the DC table is loaded
    import duckdb
    sql = mrst.dc_stock("MSA_V")[2].replace("IFF(", "IF(")
    total = lambda vals: duckdb.sql(f"SELECT {sql} FROM (VALUES {vals}) t(MSH_DC_K, MSH_DC_MSA_V)").fetchall()[0][0]   # noqa: E731
    assert total("(1::DOUBLE, 500::DOUBLE), (1, 500), (2, 500), (90000, 9000000000), (3, -7), (NULL, NULL)") == 9000000993
    assert total("(NULL::DOUBLE, NULL::DOUBLE)") is None


def test_missing_helper_columns_are_empty():
    sql = mrst.with_helpers("T", {"MSH_DEN", "MSH_FL"}, {"MSH_FL"})
    assert "NULL::FLOAT AS MSH_DEN" in sql and "x.MSH_FL AS MSH_FL" in sql


def test_warning_when_the_sale_is_of_another_day(monkeypatch):
    _ex, m = _build(monkeypatch)
    assert "holds 30 days" in m["notices"][-1]
    assert mrst.notice(datetime.date(2026, 12, 23), 23) is None


def test_other_tables_are_as_before(monkeypatch):
    ex, m = _build(monkeypatch, "V2RETAIL.REPORTING.T_OTHER")
    assert not [c for c in m["cat"]["byId"] if c.startswith("MS_")] and "ZONE" not in ex.levels
    assert scm.T_DATA not in ex.src_for(m, []) and ex.row_source is not None


def _fine_raw(name):
    key, _w, b, i = mrst.FINE[name]
    num = (mrst.FINE_NEED | {"S_MTD__SALE_Q"} | {f"B_{m}_{b}__BGT_{k}" for m in ("202612", "202701") for k in ("SALE_Q", "SALE_V", "DISP_Q", "DISP_V")}
           | {f"I_{m}_{i}__{k}" for m in ("202612", "202701") for k in ("AUTO_SALE_VAL_TTL", "AUTO_SALE_QTY_TTL", "L7D_AUTO_QTY")}) - {"ST_CD", "MAJ_CAT", "SNAPSHOT_DATE"}
    num = {c for c in num if "_None__" not in c}
    return (("ST_CD", "TEXT", None), (key, "TEXT", None), ("MAJ_CAT", "TEXT", None), ("SNAPSHOT_DATE", "DATE", None)) + tuple((c, "NUMBER", 4) for c in sorted(num))


@pytest.mark.parametrize("name", sorted(mrst.FINE))
def test_finer_tables_split_what_is_kept_by_maj_cat(monkeypatch, name):
    monkeypatch.setattr(sft, "_read", _read)
    ex = sft._build(name, _fine_raw(name))
    sft.eng.REGISTRY.remove(ex)
    m = ex._ready()
    key, word, b, _i = mrst.FINE[name]
    ids = [c for c in m["cat"]["byId"] if c.startswith("MS_")]
    assert len(ids) > 180 and word in m["notices"][1]
    gnd, disp = ex.src_for(m, ["MS_CUR_GND"]), ex.src_for(m, ["MS_MBQ"])
    assert "j.L_202612__GANDOLA * b.Y_P1" in gnd and "PARTITION BY ST_CD, MAJ_CAT" in gnd
    assert f"not by {word}: split over its rows" in m["cat"]["byId"]["MS_CUR_GND"]["tip"]
    if b:
        assert f"b.B_202612_{b}__BGT_DISP_Q" in disp and "Y_P1" not in disp and "split" not in m["cat"]["byId"]["MS_MBQ"]["tip"]
    else:   # no budget by this key: the maj-cat's, split by the sale, and the page says so
        assert "j.L_202612__DISPLAY * b.Y_P1" in disp and "NVL(S_MTD__SALE_Q, 0)" in disp
        assert "the MTD sale qty" in m["cat"]["byId"]["MS_MBQ"]["tip"] and "no budget" in m["notices"][2]
    _d, _k, inner, _w, _o, _p = ex._rows_sql(sft.eng.RowsReq(cols=ids), m)
    head = inner.split(" FROM (SELECT", 1)[0]
    assert not re.search(r"\b(SUM|COUNT|AVG)\(", head) and all(f" AS {h}" in inner for h in scm.helpers(head))


def test_own_stock_figures_are_used_where_the_table_has_them():
    day = datetime.date(2026, 12, 23)
    got = mrst.own(mrst.CLR_NAME, day, {"V_PV__STORE_HUB_SIT_QTY", "V_PV__ST_STO_PEN_QTY"})
    assert got["V_PV__STORE-HUB-SIT-QTY"][1] == "b.V_PV__STORE_HUB_SIT_QTY" and "V_PV__ST_STO_PEN_QTY" not in got
    assert "Y_K" in mrst.own(mrst.SEG_NAME, day, set())["V_PV__STORE-HUB-SIT-QTY"][1]


def test_a_store_field_the_table_has_is_not_joined():
    have = mrst.FINE_NEED | {"NEW_SIZE_DESC", "ZONE", "ST_NM"}
    add = [c for c, _l in mrst.spec(mrst.SZ_NAME, have)]
    assert "ZONE" not in add and "ST_NM" not in add and "REG" in add
    assert mrst.spec("V2RETAIL.REPORTING.T_OTHER", have) is None


def test_contb_is_of_the_store_and_its_sub_division_or_maj_cat(monkeypatch):
    ex, m = _build(monkeypatch)
    src = ex.src_for(m, CTS)
    assert "SUM(b.K_0001__STOCK_Q) OVER (PARTITION BY b.ST_CD, NVL(b.SUB_DIV, ''))" in src and "b.MAJ_CAT" not in src
    assert "NULL::FLOAT AS MSH_CT_YTD" in src   # a column the table lacks is empty, the page stays
    for name in mrst.FINE:
        monkeypatch.setattr(sft, "_read", _read)
        ex = sft._build(name, _fine_raw(name))
        sft.eng.REGISTRY.remove(ex)
        m = ex._ready()
        src = ex.src_for(m, CTS)
        assert src.count("OVER (PARTITION BY b.ST_CD, NVL(b.MAJ_CAT, ''))") == 4   # YTD is not in the test's table
        sql = m["cat"]["byId"]["MS_CT_DISP"]["sql"]
        assert "MIN(NVL(ST_CD, '')) = MAX(NVL(ST_CD, ''))" in sql and "MIN(NVL(MAJ_CAT, '')) = MAX(NVL(MAJ_CAT, ''))" in sql
        assert ("split over its rows" in m["cat"]["byId"]["MS_CT_DISP"]["tip"]) is (mrst.FINE[name][2] is None)
