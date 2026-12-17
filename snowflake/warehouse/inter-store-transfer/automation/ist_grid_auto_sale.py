"""Inter Store Transfer - auto sale plan at grid level (user 12-11-2026: "make the plan on all grid level also").

Writes PULSE.IST_GRID_AUTO_SALE: one row per store x major category x IST grid x value with AUTO_Q = auto sale plan
(AKS_GOLD.VW_MTF_SALE_DISP_<grid> SALE_Q, monthly, prorated by days) over the same window as the category plan in
PULSE.IST_BGT_INPUT (PLAN_FROM_DT .. PLAN_TO_DT: W major categories till 31-Mar, PW till 28-Feb, others 30 days).

Auto plan view -> IST grid (values checked 12-11-2026 on HB09 M_TEES_HS):
  SZ -> SZ, SEG -> RNG_SEG (+ MERGE_RNG_SEG EV/PSP, MERGE2_RNG_SEG E/VP/SP as sums), FIT -> FIT, MVGR -> M_YARN_02,
  YRN -> WEAVE_2, WVE -> FAB, CLR -> CLR (codes partly differ from the ARS colour codes), VND -> M_VND_CD.

Used by ist_grid_prep.py (grid plan) and ist_excess_grid_prep.py (Excess tab at grid level): grid sale kept =
MAX(category sale kept x grid contribution, AUTO_Q of that value).  Run: python ist_grid_auto_sale.py (also called
at the start of ist_grid_prep.py, daily 14:40 IST).
"""
import json
import os
import time

import snowflake.connector

AUTO = r"C:\Users\anupam.singh\Desktop\MISC-DESKTOP\INVENTROY REPORT\automation"
SRC = "V2RETAIL.PULSE.IST_BGT_INPUT"
OUT = "V2RETAIL.PULSE.IST_GRID_AUTO_SALE"
SIZE_ALIAS = {"XXL": "2XL", "XXXL": "3XL", "XXXXL": "4XL", "XXXXXL": "5XL"}
# auto plan view suffix -> IST grid code
VIEWS = {"SZ": "SZ", "SEG": "RNG_SEG", "FIT": "FIT", "MVGR": "M_YARN_02", "YRN": "WEAVE_2", "WVE": "FAB",
         "CLR": "CLR", "VND": "M_VND_CD"}


def connect():
    cfg = json.load(open(os.path.join(AUTO, "snowflake_config.json")))
    return snowflake.connector.connect(
        account=cfg["account"], user=cfg["user"], warehouse=cfg["warehouse"], role=cfg["role"],
        authenticator="SNOWFLAKE_JWT", private_key_file=os.path.join(AUTO, "keys", "anupam_rsa.p8"))


def value_sql(view):
    if view == "SZ":
        whens = " ".join(f"WHEN '{a}' THEN '{b}'" for a, b in SIZE_ALIAS.items())
        return f"CASE UPPER(TRIM(a.SUB_VALUE)) {whens} ELSE UPPER(TRIM(a.SUB_VALUE)) END"
    if view == "VND":
        return "COALESCE(TO_VARCHAR(TRY_TO_NUMBER(TRIM(a.SUB_VALUE))), UPPER(TRIM(a.SUB_VALUE)))"
    return "UPPER(TRIM(a.SUB_VALUE))"


def build(conn=None):
    t0 = time.time()
    own = conn is None
    conn = conn or connect()
    try:
        cur = conn.cursor()
        parts = " UNION ALL ".join(
            f"""SELECT b.ST_CD, b.MAJ_CAT, '{g}' GRID, {value_sql(v)} VALUE,
                       a.SALE_Q * (DATEDIFF(day, GREATEST(a.MONTH_DATE, b.F), LEAST(LAST_DAY(a.MONTH_DATE), b.T)) + 1)
                       / DAY(LAST_DAY(a.MONTH_DATE)) Q
                FROM V2RETAIL.AKS_GOLD.VW_MTF_SALE_DISP_{v} a
                JOIN b ON b.ST_CD = UPPER(TRIM(a.ST_CD)) AND b.MAJ_CAT = a.MAJ_CAT
                WHERE a.MONTH_DATE <= b.T AND LAST_DAY(a.MONTH_DATE) >= b.F AND a.SALE_Q > 0"""
            for v, g in VIEWS.items())
        sql = f"""
        WITH b AS (SELECT ST_CD, MAJ_CAT, PLAN_FROM_DT F, PLAN_TO_DT T FROM {SRC}),
        r AS ({parts}),
        s AS (SELECT ST_CD, MAJ_CAT, GRID, VALUE, SUM(Q) Q FROM r WHERE VALUE IS NOT NULL AND VALUE <> '' GROUP BY 1, 2, 3, 4)
        SELECT ST_CD, MAJ_CAT, GRID, VALUE, ROUND(Q, 3) AUTO_Q FROM s
        UNION ALL
        SELECT ST_CD, MAJ_CAT, 'MERGE_RNG_SEG', CASE WHEN VALUE IN ('E', 'V') THEN 'EV' ELSE 'PSP' END, ROUND(SUM(Q), 3)
        FROM s WHERE GRID = 'RNG_SEG' AND VALUE IN ('E', 'V', 'P', 'SP') GROUP BY 1, 2, 3, 4
        UNION ALL
        SELECT ST_CD, MAJ_CAT, 'MERGE2_RNG_SEG', CASE WHEN VALUE IN ('V', 'P') THEN 'VP' ELSE VALUE END, ROUND(SUM(Q), 3)
        FROM s WHERE GRID = 'RNG_SEG' GROUP BY 1, 2, 3, 4"""
        comment = ("Inter Store Transfer: auto sale plan per store x major category x grid value over the category plan "
                   "window (W till 31-Mar, PW till 28-Feb, else 30 days), prorated from AKS_GOLD.VW_MTF_SALE_DISP_<grid>. "
                   "Built by Desktop/INTER STORE TRANSFER/automation/ist_grid_auto_sale.py")
        cur.execute(f"CREATE OR REPLACE TABLE {OUT}_NEW CLUSTER BY (GRID, ST_CD) COMMENT = '{comment}' AS {sql}")
        cur.execute(f"GRANT SELECT ON TABLE {OUT}_NEW TO ROLE PULSE_SVC_ROLE")
        cur.execute(f"CREATE TABLE IF NOT EXISTS {OUT} LIKE {OUT}_NEW")
        cur.execute(f"ALTER TABLE {OUT} SWAP WITH {OUT}_NEW")
        cur.execute(f"DROP TABLE {OUT}_NEW")
        for r in cur.execute(f"SELECT GRID, COUNT(*), COUNT(DISTINCT ST_CD), ROUND(SUM(AUTO_Q)) FROM {OUT} GROUP BY 1 ORDER BY 1").fetchall():
            print(r)
        print(f"IST_GRID_AUTO_SALE built in {time.time() - t0:.0f}s", flush=True)
    finally:
        if own:
            conn.close()


if __name__ == "__main__":
    build()
