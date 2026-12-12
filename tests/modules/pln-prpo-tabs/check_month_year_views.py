"""TRF IN / PURCHASE with a MONTH row column (12-Dec-2026, user: "i want verticle month column" / "month year"): PULSE.V_PLN_TRF_IN_MY and
PULSE.V_PLN_PP_MY are their base views plus MONTH_YEAR ('JAN-2027') and MONTH_DATE - same rows, same totals.
Run with the settings of env.bat loaded:  python tests/modules/pln-prpo-tabs/check_month_year_views.py"""
import os
import sys

sys.path.insert(0, os.getcwd())
from pulse.data import snowflake as sf  # noqa: E402

cur = sf.connect("mis").cursor()
for base, qty in (("V_PLN_TRF_IN", "TRF_IN_STK_Q"), ("V_PLN_PP", "BGT_PUR_Q")):
    my = base + "_MY"
    cur.execute("SELECT COLUMN_NAME FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'PULSE' AND TABLE_NAME = %s", (my,))
    have = {r[0] for r in cur.fetchall()}
    assert {"MONTH_ID", "MONTH_YEAR", "MONTH_DATE", "MAJ_CAT", qty} <= have, f"{my} missing columns: {have}"
    tot = f"SELECT COUNT(*), ROUND(SUM({qty}), 4) FROM V2RETAIL.PULSE.{{}}"
    cur.execute(tot.format(my)); got = cur.fetchone()
    cur.execute(tot.format(base)); want = cur.fetchone()
    assert got == want, f"{my} {got} vs {base} {want}"
    cur.execute(f"SELECT COUNT_IF(MONTH_YEAR <> UPPER(TO_CHAR(MONTH_DATE, 'MON-YYYY')) OR TO_CHAR(MONTH_DATE, 'YYYYMM') <> MONTH_ID::STRING) FROM V2RETAIL.PULSE.{my}")
    assert cur.fetchone()[0] == 0, f"{my}: MONTH_YEAR / MONTH_DATE do not match MONTH_ID"
    cur.execute(f"SELECT MIN(MONTH_YEAR) FROM V2RETAIL.PULSE.{my} WHERE MONTH_ID = 202701")
    assert cur.fetchone()[0] == "JAN-2027"
    print("ok:", my, "rows + totals match", base, got)
