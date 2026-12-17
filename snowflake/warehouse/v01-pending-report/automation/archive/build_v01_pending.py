"""V01 PENDING (V2Pulse central tree): stock still lying in WM storage type V01 at every plant (V01 should always be
cleared - put away / moved to another storage type), with aging from the GR date. Source BRONZE.LQUA (full daily reload
~01:00 IST), so a daily refresh after that load is enough.
Writes V2RETAIL.GOLD.V01_PENDING (owner PROGRAMMER_DEV_ROLE).
Usage: python build_v01_pending.py [--views]
"""
import datetime as dt
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402  (Snowflake connection)

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = "V2RETAIL.GOLD.V01_PENDING"
LOG = os.path.join(HERE, "v01_pending_log.txt")


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main():
    sf = h.SF()
    sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    sf.cur.execute("USE SECONDARY ROLES ALL")
    asof = sf.q("SELECT TO_VARCHAR(CONVERT_TIMEZONE('Asia/Kolkata', LAST_ALTERED), 'DD-MM-YYYY HH24:MI') "
                "FROM V2RETAIL.INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'BRONZE' AND TABLE_NAME = 'LQUA'")[0][0]
    sql = open(os.path.join(HERE, "v01_pending.sql"), encoding="utf-8").read()
    sf.cur.execute(sql.replace("{TARGET}", TARGET).replace("{LQUA_ASOF}", asof))
    sf.cur.execute(f"GRANT SELECT ON TABLE {TARGET} TO ROLE DATA_PLATFORM_ADMIN")
    n, p, q, v = sf.q(f"SELECT COUNT(*), COUNT(DISTINCT PLANT), SUM(QTY), SUM(VALUE) FROM {TARGET}")[0]
    log(f"DONE {TARGET}: {n:,} rows, {p} plants, qty {q or 0:,.0f}, value {v or 0:,.0f}, LQUA as of {asof}")
    if "--views" in sys.argv:
        for stmt in open(os.path.join(HERE, "v01_pending_pulse_views.sql"), encoding="utf-8").read().split(";\n"):
            if stmt.strip():
                sf.cur.execute(stmt)
        log("PULSE views (re)created")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"FAILED {e!r}")
        raise
