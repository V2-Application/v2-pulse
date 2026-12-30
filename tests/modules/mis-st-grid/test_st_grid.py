"""ST-GRID-REPORT (pulse/modules/mis_st_grid.py): the Excel's columns, one UNION ALL branch per grid, blanks over several grids."""
import datetime
import re

from pulse.modules import mis_mrst_scm_tstmj as mrst
from pulse.modules import mis_st_grid as g

DAY = datetime.date(2026, 12, 27)
IDS = [cid for _b, _s, cols in g.layout(DAY) for cid, _l in cols]
RAW = ["ST_CD", "MAJ_CAT", "SEG", "DIV", "SUB_DIV", "S_MTD__SALE_V", "S_MTD__SALE_Q", "S_YTD__SALE_V", "K_0001__STOCK_Q", "V_PV__STORE-HUB-SIT-QTY"]


def _safe(c):
    return c.replace("-", "_")


def _st():
    raw = {x: RAW + [mrst.FINE[n][0]] for x, n in g.GRIDS.items()}
    raw["SIZE"] += ["B_202612_SZ__BGT_DISP_Q", "B_202612_SZ__BGT_SALE_V"]
    tables = {x: g._table(g.GRIDS[x], raw[x], _safe) for x in g.GRIDS}
    have = set()
    for x, (_s, h) in tables.items():
        have |= h | set(mrst.own(g.GRIDS[x], DAY, h))
    return {"day": DAY, "snap": {"MSH_DEN", "MSH_APF"}, "all": have, "tables": tables}


def test_the_excel_columns_in_its_order_once_each():
    assert len(IDS) == len(set(IDS)) == 126
    assert IDS[:3] == ["MS_STR_TD", "MS_STR_L7D", "MS_STR_L30D"] and IDS[-1] == "MS_QG_LYSP_F"
    assert [i for i in IDS if i.startswith("MS_CT_")] == ["MS_CT_BGT", "MS_CT_MTD", "MS_CT_YTD", "MS_CT_DISP", "MS_CT_STK"]


def test_every_branch_gives_the_same_columns_and_only_text_free_names():
    st = _st()
    groups, use = g.catalogue(DAY, st["all"])
    assert [c["id"] for x in groups for c in x["cols"]] and '"' not in "".join(c["sql"] for x in groups for c in x["cols"])
    heads = set()
    for x in g.GRIDS:
        sql = g.branch(x, use, st["tables"], st)
        assert f"'{x}' AS GRID" in sql
        heads.add(tuple(re.findall(r"::FLOAT AS ((?:GC_|MSH_)\w+)", sql.split(" FROM ")[0])))
    assert len(heads) == 1 and set(next(iter(heads))) == use


def test_a_quantity_is_blank_over_several_grids_and_contb_is_a_share():
    st = _st()
    by = {c["id"]: c for x in g.catalogue(DAY, st["all"])[0] for c in x["cols"]}
    assert by["MS_S_MTD"]["sql"] == "IFF(MIN(GRID) = MAX(GRID), SUM(GC_S_MTD__SALE_V), NULL)"
    assert by["MS_CT_MTD"]["sql"] == "100 * SUM(GC_S_MTD__SALE_V) / NULLIF(PSUM(GC_S_MTD__SALE_V), 0)"


def test_the_hub_transit_stock_is_read_in_every_grid_whatever_its_table_calls_it():
    """28-Dec-2026: read as empty where the maj-cat's is split, so FILL RATE%, SHORT and EXCESS differed from the table's own report."""
    st = _st()
    for hyphen in (True, False):
        for x in g.GRIDS:
            t = dict(st["tables"])
            if not hyphen:
                t[x] = (t[x][0], t[x][1] - {"V_PV__STORE_HUB_SIT_QTY"})   # not in the table: the maj-cat's, split
            sql = g.branch(x, {"GC_V_PV__STORE_HUB_SIT_QTY"}, t, st)
            assert "(NULL)::FLOAT AS GC_V_PV__STORE_HUB_SIT_QTY" not in sql


def test_dc_stock_in_every_grid_but_pattern():
    st = _st()
    by = {c["id"]: c for x in g.catalogue(DAY, st["all"])[0] for c in x["cols"]}
    for cid, h in (("MS_MSA_V", "MSA_V"), ("MS_MSA_Q", "MSA_Q"), ("GR_PG_V", "PG_V"), ("GR_PG_Q", "PG_Q")):
        assert by[cid]["sql"] == f"IFF(MIN(GRID) = MAX(GRID), {mrst.dc_stock(h)[2]}, NULL)" and by[cid]["label"].startswith("TTL-")
    for x, n in g.GRIDS.items():
        sql = g.branch(x, {"MSH_DC_K", "MSH_DC_PG_Q"}, st["tables"], st)
        assert (f"FROM {mrst.DC_OF[n]} GROUP BY" in sql) if x != "PATTERN" else ("T_DC_MJ" not in sql and "NULL::FLOAT AS MSH_DC_K" in sql)


def test_only_app_and_gm():
    st = _st()
    assert all(g.branch(x, set(), st["tables"], st).endswith(" WHERE SEG IN ('APP', 'GM')") for x in g.GRIDS)


def test_contb_is_of_the_store_and_seg_within_each_grid():
    """29-Dec-2026, Nikhil: rows of 1 - 5% under a total of 200% - each grid is 100% on its own, however GRID is filtered."""
    ex = g.build(None, None, _safe, "/x", "CFG")
    by = {c["id"]: c["sql"] for x in g.catalogue(DAY, _st()["all"])[0] for c in x["cols"]}
    share, area = ex._psum_row(by["MS_CT_MTD"], g.GRAIN), ex._psum_row(by["GR_ST_RVS"], g.GRAIN)
    assert re.findall(r"PARTITION BY ([^)]*)", share) == ["ST_CD, SEG, GRID"]
    assert re.findall(r"PARTITION BY ([^)]*)", area) == ["ST_CD, SEG, GRID"] and "PSUM" not in share + area
    assert re.findall(r"PARTITION BY ([^)]*)", ex._psum_row(by["MS_CT_MTD"], ["ST_CD", "GRID"])) == ["ST_CD, GRID"]
    assert ex.fast_spec["page"] == (g.GRAIN, ex.psum_rows)
    assert "GPSUM" not in g.eng.psum_sql(by["GR_ST_RVS"], None) and "OVER ()" in g.eng.psum_sql(by["GR_ST_RVS"], None)


def test_a_total_of_contb_is_100_for_each_seg():
    """28-Dec-2026, Nikhil: "it should show 200%, 100% of APP and 100% GM"."""
    by = {c["id"]: c for x in g.catalogue(DAY, _st()["all"])[0] for c in x["cols"]}
    assert {k for k, c in by.items() if c.get("total_sql")} == {"MS_CT_BGT", "MS_CT_MTD", "MS_CT_YTD", "MS_CT_DISP", "MS_CT_STK"}
    import duckdb
    sql = by["MS_CT_MTD"]["total_sql"].replace("IFF(", "IF(")

    def total(*rows):
        vals = ", ".join(f"('{s}', {v})" for s, v in rows)
        return duckdb.sql(f"SELECT {sql} FROM (VALUES {vals}) t(SEG, GC_S_MTD__SALE_V)").fetchall()[0][0]
    assert total(("APP", 5), ("APP", 7), ("GM", 1)) == 200 and total(("APP", 5)) == 100
    assert total(("APP", 5), ("GM", 0), ("GM", "NULL")) == 100 and total(("GM", "NULL")) is None
