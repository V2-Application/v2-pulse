"""PURCHASE tab source (12-Dec-2026): PULSE.V_PLN_TRF_REQ_OUT must expose every column the report reads and keep every row
of DFS's AKS_GOLD.VW_MTF_TRF_REQ_VS_OUT_LIVE (the product-master join must not drop or duplicate rows).
Run with the settings of env.bat loaded:  python tests/modules/pln-prpo-tabs/check_trf_req_out_view.py"""
import os
import sys

sys.path.insert(0, os.getcwd())
from pulse.data import snowflake as sf  # noqa: E402

VIEW, SRC = "V2RETAIL.PULSE.V_PLN_TRF_REQ_OUT", "V2RETAIL.AKS_GOLD.VW_MTF_TRF_REQ_VS_OUT_LIVE"
COLS = ["MONTH_ID", "MONTH_YEAR", "RDC_CD", "RDC_NM", "SEG", "DIV", "SUB_DIV", "MAJ_CAT", "SSN", "STORES",
        "TRF_IN_REQ_Q", "CM_TRF_OUT_Q", "REQ_VS_OUT_DIFF"]

cur = sf.connect("mis").cursor()
cur.execute("SELECT COLUMN_NAME FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'PULSE' AND TABLE_NAME = 'V_PLN_TRF_REQ_OUT'")
have = {r[0] for r in cur.fetchall()}
missing = [c for c in COLS if c not in have]
assert not missing, f"{VIEW} is missing columns: {missing}"

tot = "SELECT COUNT(*), ROUND(SUM(TRF_IN_REQ_Q), 4), ROUND(SUM(CM_TRF_OUT_Q), 4) FROM {}"
cur.execute(tot.format(VIEW)); got = cur.fetchone()
cur.execute(tot.format(SRC)); want = cur.fetchone()
assert got == want, f"rows / totals differ: view {got} vs source {want}"
cur.execute(f"SELECT COUNT_IF(SEG IS NULL) FROM {VIEW}")
print("ok:", len(COLS), "columns; rows + totals match the source", got, "; rows without SEG:", cur.fetchone()[0])
