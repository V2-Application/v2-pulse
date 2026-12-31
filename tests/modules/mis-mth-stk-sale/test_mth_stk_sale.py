"""MONTHLY-STOCK-SALE-STORE (pulse/modules/mis_mth_stk_sale.py): the Excel's columns, how its figures add up, the month dropdown. No database."""
import datetime
import re

from pulse.modules import mis_explorer_engine as eng
from pulse.modules import mis_mth_stk_sale as m
from pulse.modules import mis_sf_table as sft
from pulse.modules.mis_alc_st_art import xl

COLS = {c[2]: c for c in m.columns()}


def explorer(asked):
    def read(sql, params=None):
        asked.append((sql, params))
        if "INFORMATION_SCHEMA" in sql:
            return ["T", "N"], [("2026-08-25 16:13:00", "ST_FLR_MAJ_CAT_AUTO_GANDOLA_MO"), ("2026-08-18 10:00:00", "ST_MASTER")]
        return ["M", "N"], [(202612, 5), (202604, 5), (202701, 5), (202504, 5)]
    ex = m.build(read, None, None, "/x", "V2RETAIL.PULSE.CFG")
    eng.REGISTRY.remove(ex)
    return ex


def test_every_excel_column_but_the_separators():
    assert [c[0] for c in m.columns()] == [xl(i) for i in range(1, 72) if xl(i) not in ("Q", "AJ")]
    assert len(COLS) == 69 and {c[3:] for c in COLS if c.startswith("_d_")} == set(m.LEVELS) - {"STATE", "STATUS", "MONTH_ID"}


def test_sql_uses_known_helpers_and_only_the_joins_it_needs():
    used = {h for c in COLS.values() for h in re.findall(r"\bMS_\w+", c[5])}
    assert used <= set(m.exprs())
    assert not any(t in m.from_sql({"MS_LW_SQ"}) for t in (m.SALE, m.DISP, "ROW_NUMBER"))
    assert all(t in m.from_sql(used) for t in (m.SALE, m.DISP, m.STORE)) and m.from_sql(used).count("ROW_NUMBER") == 2


def test_store_fixtures_count_once_and_averages_are_not_added_over_months():
    assert "SUM(DISTINCT CAST(MS_KS" in COLS["MSS_FIX"][5] and "SUM(DISTINCT CAST(MS_KF" in COLS["MSS_INST"][5]
    for c in ("MSS_FIX", "MSS_INST", "MSS_BQ", "MSS_MQ", "MSS_LW_SQ", "MSS_L6M_SV"):
        assert COLS[c][5].endswith("/ NULLIF(COUNT(DISTINCT MS_MN), 0)"), c
    assert COLS["MSS_SQ"][5] == "SUM(MS_SQ)" and COLS["MSS_SV"][5] == "SUM(MS_SV)"


def test_months_open_with_this_one():
    rows = [(x, 1) for x in (202504, 202603, 202604, 202612, 202701)]
    assert [o["label"] for o in m.months(rows, datetime.date(2026, 12, 31))] == ["DEC-26", "APR-26", "JAN-27", "APR-25", "MAR-26"]
    assert m.months(rows, datetime.date(2029, 1, 1))[0]["value"] == "202701" and m.months([], datetime.date(2026, 1, 1)) == []


def test_explorer_and_registered():
    ex = explorer([])
    got = ex.meta_fn(False)
    assert got["ready"]["as_of"] == "2026-08-25" and ex.pick["multi"] and ex.pick["col"] == "MONTH_ID" and ex.pick["noun"] == "month"
    assert m.PICK in ex.total_keys   # TOTAL follows the ticked months
    assert sft.STACKED[m.NAME] is m
