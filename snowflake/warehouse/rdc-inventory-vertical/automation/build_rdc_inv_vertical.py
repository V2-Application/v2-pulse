"""RDC-INVENTORY VERTICAL REPORT: rebuild the SILVER.VW_INV_MR_ST_MJ_VERTICAL_ALL_GRID logic (MIS inventory report,
vertical grid) for RDC plants only (SLV_MIS_STORE_MASTER.ST_TYP = 'DC'), plus major category SEASON, into
V2RETAIL.GOLD.RDC_INV_ATTR (attributes as columns) and RDC_INV_VERTICAL_GRID, owned by PROGRAMMER_DEV_ROLE (SQL: rdc_inv_vertical_grid.sql). The source view is
computed at read time over ~25M rows (about 2 min a query), too slow for V2Pulse, and has no season.

Rebuilds only when BRONZE.MIS_VERT_INV_ART_LOG has a newer build than the GOLD table (the base is built ~07:15 IST and
sometimes re-run at 08:00), so the hourly task is cheap. `--force` rebuilds anyway.
PULSE views on top: rdc_inv_vertical_pulse_views.sql (run with --views)."""
import datetime as dt
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = "V2RETAIL.GOLD.RDC_INV_VERTICAL_GRID"
ATTR = "V2RETAIL.GOLD.RDC_INV_ATTR"   # wide: grid attributes as columns (V2Pulse dataset)
SRC = "V2RETAIL.SILVER.VW_INV_MR_ST_MJ_VERTICAL_ALL_GRID"
LOG = os.path.join(HERE, "rdc_inv_vertical_log.txt")


def log(msg):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def run_sql_file(cur, path):
    for stmt in open(path, encoding="utf-8").read().split(";\n"):
        if stmt.strip():
            cur.execute(stmt)


def main():
    force = "--force" in sys.argv
    c = connect()
    cur = c.cursor()
    cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    cur.execute("USE SECONDARY ROLES ALL")
    cur.execute("SELECT MAX(BUILT_AT), MAX(AS_OF_DATE) FROM V2RETAIL.BRONZE.MIS_VERT_INV_ART_LOG")
    built_at, as_of = cur.fetchone()
    have = None
    if not force:
        try:
            cur.execute(f"SELECT MAX(SRC_BUILT_AT) FROM {TARGET}")
            have = cur.fetchone()[0]
        except Exception:
            have = None
    if have is not None and have >= built_at:
        log(f"up to date (source build {built_at}, as of {as_of})")
    else:
        t = dt.datetime.now()
        sql = open(os.path.join(HERE, "rdc_inv_vertical_grid.sql"), encoding="utf-8").read()
        for stmt in sql.replace("{TARGET}", TARGET).replace("{ATTR}", ATTR).replace("{BUILT_AT}", str(built_at)).split(";\n"):
            if stmt.strip():
                cur.execute(stmt)
        for tbl in (ATTR, TARGET):
            cur.execute(f"GRANT SELECT ON TABLE {tbl} TO ROLE DATA_PLATFORM_ADMIN")
        cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT ST_CD), SUM(CL_V), (SELECT COUNT(*) FROM {TARGET}) FROM {ATTR}")
        n, plants, clv, ng = cur.fetchone()
        log(f"rebuilt as of {as_of}: {n} attr rows, {ng} grid rows, {plants} RDC plants, closing value {clv:,.0f}, "
            f"{(dt.datetime.now() - t).seconds}s")
    if "--views" in sys.argv:
        run_sql_file(cur, os.path.join(HERE, "rdc_inv_vertical_pulse_views.sql"))
        log("PULSE views (re)created")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"FAILED {e!r}")
        raise
