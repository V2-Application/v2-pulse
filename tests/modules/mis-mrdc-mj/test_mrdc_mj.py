"""The MR-DC-MJ layout on REPORTING.T_DC_MJ (pulse/modules/mis_mrdc_mj.py) - no database.
Run: python -m pytest tests/modules/mis-mrdc-mj"""
import datetime
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))

from pulse.modules import mis_mrdc_mj as mrdc   # noqa: E402
from pulse.modules import mis_mrst_scm as scm   # noqa: E402
from pulse.modules import mis_mrst_scm_tstmj as mrst   # noqa: E402
from pulse.modules import mis_sf_table as sft   # noqa: E402

DAY = datetime.date(2026, 12, 23)
TEXT = ("SEG", "DIV", "SUB_DIV", "MAJ_CAT", "SSN")
EXTRA = {"K_0006__STOCK_Q", "K_V2R_V04_DH24__STOCK_Q", "K_DH24_PRD__STOCK_Q", "K_0033_DH24__STOCK_Q", "K_0033_DH24__STOCK_V", "K_0033_DK04__STOCK_Q",
         "S_TD__SALE_V", "S_TD__GM_V", "TR_L7D__AVG_GP_PSF", "L_202612__DISPLAY", "TR_NOW__PER_PC_AREA"}
RAW = tuple((c, "TEXT", None) for c in TEXT) + (("SNAPSHOT_DATE", "DATE", None),) + tuple(
    (c, "NUMBER", 4) for c in sorted((mrdc.NEED | EXTRA) - set(TEXT) - {"SNAPSHOT_DATE"}))


def _build(monkeypatch, name=mrdc.NAME):
    monkeypatch.setattr(sft, "_read", lambda sql, params=None: ([], [(DAY, 30)] if "MAX(S_MTD__SAL_DAYS)" in sql else []))
    ex = sft._build(name, RAW)
    sft.eng.REGISTRY.remove(ex)
    return ex, ex._ready()


def _by(have=()):
    return {c[2]: c for c in mrdc.columns(set(have) | {c for c, _t, _n in RAW}, DAY, 30)}


def test_the_columns_sit_on_the_letters_of_the_excel(monkeypatch):
    cols = mrdc.columns({c for c, _t, _n in RAW}, DAY, 30)
    at = {c[2]: c[0] for c in cols}
    assert len(cols) == len(at) == 444 and cols[-1][0] == "QX"
    assert [at[k] for k in ("_d_MAJ_CAT", "MD_MBQ", "MD_FRK_Q_V02", "MD_KOL_V_V02", "MD_TTL_BGLR_V", "MD_STR_TD", "MD_HV", "MD_TRG_Q", "MD_OTB_5", "MD_CT_PYTD")] == [
        "D", "N", "BK", "FI", "JD", "LH", "MC", "NK", "PF", "QL"]
    assert {c[1].split(" / ")[1] for c in cols if c[1].startswith("DEL-PND-Q")} == {"DEC", "JAN", "FEB", "MAR", "APR", "MAY"}
    _ex, m = _build(monkeypatch)
    assert [c for c in m["cat"]["byId"] if c.startswith("MD_")] == [c[2] for c in cols if c[2].startswith("MD_")]


def test_a_row_has_no_aggregate_and_every_helper_it_reads(monkeypatch):
    ex, m = _build(monkeypatch)
    ids = [c for c in m["cat"]["byId"] if c.startswith("MD_")]
    _d, _k, inner, _w, _o, _p = ex._rows_sql(sft.eng.RowsReq(cols=ids), m)
    head = inner.split(" FROM (SELECT b.*", 1)[0]
    assert head != inner and not re.search(r"\b(SUM|COUNT|AVG)\(", head)
    assert all(f" AS {h}" in inner for h in mrdc.helpers(head))


def test_joins_only_for_the_columns_that_need_them(monkeypatch):
    ex, m = _build(monkeypatch)
    tabs = lambda *k: {n for n, t in (("st", mrst.NAME + " "), ("sc", scm.T_SNAP + " "), ("pp", mrdc.T_PP + " ")) if t in ex.src_for(m, list(k))}   # noqa: E731
    assert tabs() == tabs("S_MTD__SALE_V") == tabs("MD_SQ_0001") == tabs("MD_SPSF_L7D") == set()
    assert tabs("MD_BSH_Q") == {"st"} and tabs("MD_MJ_STA") == {"sc"} and tabs("MD_OTB_3") == tabs("MD_CT_PMTD") == {"pp"}
    assert "b.MDH_RN = 1" in ex.src_for(m, ["MD_IPR_0"])   # the plan once per maj-cat


def test_the_dc_totals_add_what_the_excel_adds():
    by = _by()
    assert "K_0033_DH24__STOCK_Q" in by["MD_TTL_FRK_Q"][5]
    assert "K_0033" not in by["MD_TTL_FRK_V"][5] and "K_0033" not in by["MD_TTL_BGLR_Q"][5]


def test_no_source_is_blank_and_says_so():
    by = _by()
    for c in ("MD_FRK_Q_MBQ", "MD_FRK_Q_V17", "MD_SAME_ST", "MD_MJ_AREA", "MD_FINAL_AREA"):
        assert by[c][5] == "CAST(NULL AS FLOAT)" and "no source yet" in by[c][6]


def test_otb_takes_over_a_shortfall_only():
    sql = mrdc._pp_sql(DAY)
    assert "APR0 - PNQ0 - GREATEST(G_MTD_Q, 0) AS OTB0" in sql and "LEAST(OTB4, 0) + APR5 - PNQ5 AS OTB5" in sql
    assert "M = '2027-06', NVL(PNV, 0), 0" in sql


def test_warning_when_the_sale_is_of_another_day(monkeypatch):
    _ex, m = _build(monkeypatch)
    assert "holds 30 days" in m["notices"][-1] and mrdc.notice(DAY, 23) is None


def test_other_tables_are_as_before(monkeypatch):
    ex, m = _build(monkeypatch, "V2RETAIL.REPORTING.T_OTHER")
    assert not [c for c in m["cat"]["byId"] if c.startswith("MD_")] and ex.row_source is not None


def _fine(monkeypatch, name):
    key, _w, bt, it, _g = mrdc.FINE[name]
    num = name in mrdc.GRID_KEY   # the vendor: a number, and its name for the PR-PO grid
    raw = RAW + (((key, "NUMBER", 0), (mrdc.GRID_KEY[name], "TEXT", None)) if num else ((key, "TEXT", None),)) + (() if bt is None else tuple((c, "NUMBER", 4) for m in ("202612", "202701") for c in (
        *(f"B_{m}_{bt}__BGT_{x}" for x in ("SALE_Q", "SALE_V", "DISP_Q", "DISP_V")), *(f"I_{m}_{it}__{x}" for x in ("L7D_AUTO_QTY", "AUTO_SALE_VAL_TTL", "AUTO_SALE_QTY_TTL")))))
    monkeypatch.setattr(sft, "_read", lambda sql, params=None: ([], [(DAY, 30)] if "MAX(S_MTD__SAL_DAYS)" in sql else []))
    ex = sft._build(name, raw)
    sft.eng.REGISTRY.remove(ex)
    return ex, ex._ready()


@pytest.mark.parametrize("name", sorted(set(mrdc.FINE) - mrdc.GRID_ONLY))
def test_finer_tables_have_the_same_layout_on_their_own_budget(monkeypatch, name):
    ex, m = _fine(monkeypatch, name)
    key, _w, bt, it, grid = mrdc.FINE[name]
    by = {k: c for k, c in m["cat"]["byId"].items() if k.startswith("MD_")}
    assert list(by) == [k for k in _by() if k.startswith("MD_")]
    own = bt is not None
    assert by["MD_MBQ"]["sql"] == (f"SUM(B_202612_{bt}__BGT_DISP_Q)" if own else "SUM(MDH_J_C_DISPLAY)")
    assert by["MD_AQ_L7D"]["sql"] == (f"SUM(I_202612_{it}__L7D_AUTO_QTY)" if own else "SUM(MDH_J_C_L7D_AUTO_QTY)")
    assert any("as a guide, not as a plan" in x for x in m["notices"]) is not own and ("MTD sale qty" in by["MD_BSH_Q"]["tip"]) is not own
    assert not [k for k, c in by.items() if re.search(r"\bL_2026|\bI_20\d+_MJ|\bS_\w+__AVG_", c["sql"])]
    assert "split over its rows" in by["MD_CUR_GND"]["tip"] and ("display budget" if own else "MTD sale qty") in by["MD_CUR_GND"]["tip"] and ("split" in by["MD_PND_1"]["tip"]) is (grid is None)
    _d, _k, inner, _w2, _o, _p = ex._rows_sql(sft.eng.RowsReq(cols=list(by)), m)
    head = inner.split(" FROM (SELECT b.*", 1)[0]
    assert head != inner and not re.search(r"\b(SUM|COUNT|AVG)\(", head) and all(f" AS {h}" in inner for h in mrdc.helpers(head))
    st = ex.src_for(m, ["MD_BSH_Q"])
    assert f"FROM {mrdc.ST_FINE[name]} " in st and f"st.K4 = NVL(b.{mrdc._key(name)}, '')" in st
    assert "b.MDH_J" not in ex.src_for(m, list(by))   # a helper is not a column of the row it is made for
    pp = ex.src_for(m, ["MD_IPR_1"])
    assert (f"GRID_TYPE = '{grid}'" in pp if grid else "GRID_TYPE" not in pp and "q.PNQ * s.Y AS PNQ" in pp) and ("h.ST_CD IS NULL" in st) is not own
    assert "b.MDH_RS = 1" in st and f"PARTITION BY MAJ_CAT, NVL({mrdc.GRID_KEY.get(name, key)}, '')" in pp and "pp.RS = b.MDH_GK" in pp and "= 0, 'NA'" in pp


def test_a_split_is_a_share_of_the_maj_cat(monkeypatch):
    ex, m = _fine(monkeypatch, mrdc.NAME + "_RNG_SEG")
    src = ex.src_for(m, ["MD_CUR_GND"])
    assert "j.L_202612__GANDOLA * b.Y_P1" in src and "1 / COUNT(*) OVER (PARTITION BY NVL(MAJ_CAT, '')" in src and "GREATEST(NVL(B_202612_RNG_SEG__BGT_DISP_Q, 0), 0)" in src
    assert "MDH_GK" not in src and " j ON " not in ex.src_for(m, ["MD_SQ_0001"])


def test_contb_is_of_the_sub_division_and_in_a_finer_table_of_the_maj_cat(monkeypatch):
    cts = ["MD_CT_" + k for k in ("STK", "MTD", "YTD", "BGT", "DISP", "MSA", "PMTD", "PYTD")]
    ex, m = _build(monkeypatch)
    assert all("SUB_DIV" in m["cat"]["byId"][c]["sql"] and "MAJ_CAT" not in m["cat"]["byId"][c]["sql"] for c in cts)
    assert ex.src_for(m, cts).count("OVER (PARTITION BY NVL(b.SUB_DIV, ''))") == 8
    for name in set(mrdc.FINE) - mrdc.GRID_ONLY:
        ex, m = _fine(monkeypatch, name)
        assert all("MAJ_CAT" in m["cat"]["byId"][c]["sql"] and "SUB_DIV" not in m["cat"]["byId"][c]["sql"] for c in cts)
        src = ex.src_for(m, cts)
        assert src.count("OVER (PARTITION BY NVL(b.MAJ_CAT, ''))") == 8 and "NVL(b.SUB_DIV, ''))" not in src
        assert "PARTITION BY NVL(b.SUB_DIV, '')" in ex.src_for(m, ["MD_SPSF_L7D"])   # SUB-DIV-GP stays
