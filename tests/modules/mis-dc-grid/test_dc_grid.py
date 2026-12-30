"""DC-GRID-REPORT (pulse/modules/mis_dc_grid.py): the MR-DC-MJ layout by SEG x grid x grid value, one UNION ALL branch per grid."""
import datetime
import re

import duckdb

from pulse.modules import mis_dc_grid as g
from pulse.modules import mis_mrdc_mj as mrdc

DAY = datetime.date(2026, 12, 27)
RAW = ["MAJ_CAT", "SEG", "DIV", "SUB_DIV", "SSN", "SNAPSHOT_DATE", "S_MTD__SALE_V", "S_MTD__SALE_Q", "S_LYSP_MONTH__SALE_V", "K_0001__STOCK_Q", "K_0006__STOCK_Q",
       "TR_L7D__TTL_AREA", "TR_L7D__AVG_GP_PSF"]


def _st():
    raw = {x: RAW + [mrdc.FINE[n][0]] for x, n in g.GRIDS.items()}
    raw["SIZE"] += ["B_202612_SZ__BGT_DISP_Q", "B_202612_SZ__BGT_SALE_V"]
    raw["VENDOR"] += ["MERGE_VENDOR_NAME", "B_202612_VND__BGT_DISP_Q"]
    return {"day": DAY, "tables": {x: g._table(n, raw[x], lambda c: c.replace("-", "_")) for x, n in g.GRIDS.items()}}


def _cat(st=None):
    st, have = st or _st(), set()
    for x, (_s, h) in st["tables"].items():
        have |= h | set(mrdc._alias(g.GRIDS[x], DAY))
    groups, use = g.catalogue(DAY, have)
    return {c["id"]: c for x in groups for c in x["cols"]}, use


def test_it_has_the_dc_layout_in_its_order():
    want = [c[2] for c in mrdc._columns(set(), DAY, None, True) if not c[2].startswith("_d_")]
    by, _u = _cat()
    assert set(by) == set(want) and len(want) == len(set(want)) == 439
    assert g.build(None, None, str, "/x", "CFG").default_cols == want


def test_every_branch_gives_the_same_columns():
    st, heads = _st(), set()
    _by, use = _cat(st)
    for x in g.GRIDS:
        sql = g.branch(x, use, st)
        assert f"'{x}' AS GRID" in sql and sql.endswith(" WHERE SEG IN ('APP', 'GM')")
        head = sql.split(" AS GRID_VALUE", 1)[1].split(" FROM ", 1)[0]
        heads.add(tuple(re.findall(r"::(?:FLOAT|VARCHAR) AS (\w+)", head)))
    assert heads == {tuple(sorted(use))}


def test_a_grid_reads_its_own_budget_or_the_maj_cats_split():
    st, n = _st(), "L_202612__DISPLAY"
    assert f"(B_202612_SZ__BGT_DISP_Q)::FLOAT AS {n}" in g.branch("SIZE", {n}, st)
    for x in ("MRP", "BODY-STYLE", "WEAVE-1"):
        assert f"(MDH_J_C_DISPLAY)::FLOAT AS {n}" in g.branch(x, {n}, st)
    assert f"FROM {mrdc.mrst.MRP_NAME} " in g.branch("MRP", {"MDH_BSH"}, st)
    body = g.branch("BODY-STYLE", {"MDH_BSH"}, st)
    assert "NULL::FLOAT AS MDH_BSH" in body and "T_ST_MJ" not in body   # no store table has the body style


def test_what_adds_up_is_blank_over_several_grids():
    by, _u = _cat()
    for k in ("MD_S_MTD_V", "MD_SQ_0001", "MD_CUR_GND", "MD_ALC_GND", "MD_BSH_N", "MD_AEX_N", "MD_IPR_1", "MD_OTB_2"):
        assert by[k]["sql"].startswith("IFF(MIN(GRID) = MAX(GRID), SUM("), k
    assert not [k for k in ("MD_FR_Q", "MD_GMP_MTD", "MD_ASP_MRP", "MD_PSF_L7D", "MD_CT_MTD") if by[k]["sql"].startswith("IFF(MIN(GRID)")]


def test_contb_is_of_the_seg_within_each_grid_and_a_total_100_for_each_seg():
    by, _u = _cat()
    assert {k for k, c in by.items() if c.get("total_sql")} == {"MD_CT_" + k for k in ("STK", "MTD", "YTD", "BGT", "DISP", "MSA", "PMTD", "PYTD")}
    c = by["MD_CT_MTD"]
    ex = g.build(None, None, str, "/x", "CFG")
    assert re.findall(r"PARTITION BY ([^)]*)", ex._psum_row(c["sql"], g.GRAIN)) == ["SEG, GRID"] and ex.fast_spec["page"] == (g.GRAIN, ex.psum_rows)
    assert "MTD sale value, each grid on its own" in c["tip"] and "maj-cat's MTD" not in c["tip"]

    def total(*rows):
        vals = ", ".join(f"('{s}', {v})" for s, v in rows)
        return duckdb.sql(f"SELECT {c['total_sql'].replace('IFF(', 'IF(')} FROM (VALUES {vals}) t(SEG, MDH_C_MTD)").fetchall()[0][0]
    assert total(("APP", 5), ("GM", 1)) == 200 and total(("APP", 5), ("GM", 0)) == 100 and total(("GM", "NULL")) is None


def test_the_sub_division_gp_is_weighted_when_a_row_has_several():
    by, _u = _cat()
    assert not [k for k, c in by.items() if "SUB_DIV" in c["sql"]] and "COUNT(*) > 1" not in by["MD_HV"]["sql"]
    assert "SUM(MDH_SP_L7D * TR_L7D__TTL_AREA::FLOAT)" in by["MD_SPSF_L7D"]["sql"]


def test_the_two_new_tables_own_reports_stay_as_they_are():
    for n in mrdc.GRID_ONLY:
        assert not mrdc.spec(n, mrdc.NEED | {mrdc.FINE[n][0]})
    assert mrdc.spec(mrdc.NAME + "_FIT", mrdc.NEED | {"M_FIT"})


def test_the_grids_a_filter_leaves_out_are_not_in_the_query():
    """28-Dec-2026: Snowflake compiles 6 - 8 s for each grid."""
    q = "SELECT 1 FROM (x) b WHERE (TO_VARCHAR(SEG) IN (%s)) AND (TO_VARCHAR(GRID) IN (%s, %s)) AND (TO_VARCHAR(DIV) IN (%s))"
    assert g.picked(q, ["APP", "FIT", "CLR", "MENS"]) == {"FIT", "CLR"}
    assert g.picked("SELECT 1 FROM (x) b", []) is None and g.picked(q.replace("(TO_VARCHAR(GRID)", "(NOT TO_VARCHAR(GRID)"), ["APP", "FIT", "CLR", "MENS"]) is None
    assert g.picked(q.replace(" AND (TO_VARCHAR(GRID)", " OR (TO_VARCHAR(GRID)"), ["APP", "FIT", "CLR", "MENS"]) is None
