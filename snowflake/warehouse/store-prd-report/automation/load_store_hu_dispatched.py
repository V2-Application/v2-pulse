"""Live-SAP state of store-packed HUs, to drop HUs that have left the store from STORE PRD-0005.

BRONZE.VEKP/VEPO are loaded once on the HU's creation day, so a store HU packed in 0005 keeps VPOBJ 12 / WERKS=store
in Snowflake even after it is shipped to the RDC and GRC'd there (e.g. HU 1007642887, HP16 -> DP01 on 05-09-2026).
This pulls every live SAP VEKP row changed per day (AEDAT), keeps only the store-packed HUs, and merges them into
GOLD.STORE_HU_DISPATCHED. View GOLD.V_STORE_PRD_0005_HU_ART skips a HU when live VPOBJ = '01' (on an outbound
delivery) or live WERKS is no longer the packing store (that HU stays VPOBJ '12' in SAP but moves to the RDC).

Usage: python load_store_hu_dispatched.py            (incremental: from last AEDAT loaded - 3 days)
       python load_store_hu_dispatched.py 20260131   (backfill from that AEDAT)
"""
import datetime as dt
import os
import sys
import time
import traceback
import urllib.error

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
from build_bin_art_report import connect  # noqa: E402  (shared key-pair Snowflake login)
from build_bulk_bin_report import sap_call as _sap_call  # noqa: E402  (live SAP via v2-universal-mcp HTTP)

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "run_log.txt")
TABLE = "V2RETAIL.GOLD.STORE_HU_DISPATCHED"
FIELDS = ["VENUM", "VPOBJ", "VPOBJKEY", "WERKS", "STATUS", "AEDAT"]


def log(msg):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} [hu_dispatched] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def sap_call(tool, args, tries=6):
    """Retry wrapper: the office link to the MCP worker drops TLS handshakes now and then."""
    for n in range(tries):
        try:
            return _sap_call(tool, args)
        except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
            if n == tries - 1 or isinstance(e, urllib.error.HTTPError):
                raise
            log(f"  SAP call retry {n + 1}: {e}")
            time.sleep(5 * (n + 1))


def main():
    t0 = time.time()
    conn = connect()
    cur = conn.cursor()
    cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")   # owner of GOLD objects
    cur.execute(f"CREATE TABLE IF NOT EXISTS {TABLE} (VENUM VARCHAR, VPOBJ VARCHAR, VPOBJKEY VARCHAR, WERKS VARCHAR, "
                f"STATUS VARCHAR, AEDAT VARCHAR, "
                f"LOADED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP())")
    if len(sys.argv) > 1:
        start = dt.datetime.strptime(sys.argv[1], "%Y%m%d").date()
    else:
        cur.execute(f"SELECT MAX(AEDAT) FROM {TABLE}")
        last = cur.fetchone()[0]
        if not last:
            raise RuntimeError("table empty - run a backfill with a start date first")
        start = dt.datetime.strptime(last, "%Y%m%d").date() - dt.timedelta(days=3)
    log(f"Run started, AEDAT from {start:%d-%m-%Y}")

    # store-packed HUs (VPOBJ 12 in Snowflake, VEPO in sloc 0005) - the only VENUMs worth keeping
    cur.execute("""SELECT DISTINCT k.VENUM FROM V2RETAIL.BRONZE.VEKP k
                   JOIN V2RETAIL.BRONZE.VEPO p ON p.VENUM = k.VENUM AND p.LGORT = '0005'
                   WHERE k.VPOBJ = '12' AND k.ERDAT >= %s""", ((start - dt.timedelta(days=400)).strftime("%Y%m%d"),))
    store_hus = {r[0] for r in cur.fetchall()}
    log(f"  {len(store_hus)} store-packed HUs in Snowflake")

    rows, d = [], start
    while d <= dt.date.today():
        res = sap_call("sap_read_table", {"env": "prod", "table": "VEKP", "fields": FIELDS,
                                          "where": f"AEDAT = '{d:%Y%m%d}'", "limit": 500000})
        got = res.get("rows", [])
        if res.get("row_count", len(got)) != len(got):
            raise RuntimeError(f"{d}: row_count {res.get('row_count')} != rows {len(got)}")
        keep = [tuple((r.get(f) or "").strip() for f in FIELDS) for r in got if r.get("VENUM") in store_hus]
        log(f"  {d:%d-%m-%Y}: {len(got)} HUs changed, {len(keep)} store-packed")
        rows += keep
        d += dt.timedelta(days=1)

    stage = TABLE + "_STAGE"
    cur.execute(f"CREATE OR REPLACE TEMPORARY TABLE {stage} (VENUM VARCHAR, VPOBJ VARCHAR, VPOBJKEY VARCHAR, WERKS VARCHAR, "
                f"STATUS VARCHAR, AEDAT VARCHAR)")
    for i in range(0, len(rows), 16000):
        cur.executemany(f"INSERT INTO {stage} VALUES (%s, %s, %s, %s, %s, %s)", rows[i:i + 16000])
    cur.execute(f"""MERGE INTO {TABLE} t USING (SELECT * FROM {stage} QUALIFY ROW_NUMBER() OVER
                      (PARTITION BY VENUM ORDER BY AEDAT DESC) = 1) s ON t.VENUM = s.VENUM
                    WHEN MATCHED THEN UPDATE SET VPOBJ = s.VPOBJ, VPOBJKEY = s.VPOBJKEY, WERKS = s.WERKS,
                                                 STATUS = s.STATUS, AEDAT = s.AEDAT,
                                                 LOADED_AT = CURRENT_TIMESTAMP()
                    WHEN NOT MATCHED THEN INSERT (VENUM, VPOBJ, VPOBJKEY, WERKS, STATUS, AEDAT)
                                         VALUES (s.VENUM, s.VPOBJ, s.VPOBJKEY, s.WERKS, s.STATUS, s.AEDAT)""")
    for role in ("DATA_PLATFORM_ADMIN", "PULSE_SVC_ROLE"):
        cur.execute(f"GRANT SELECT ON TABLE {TABLE} TO ROLE {role}")
    cur.execute(f"SELECT COUNT(*), MAX(AEDAT) FROM {TABLE}")
    log(f"Run OK: {len(rows)} rows merged, table now {cur.fetchone()} in {time.time() - t0:.0f}s")
    conn.close()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("Run FAILED\n" + traceback.format_exc())
        sys.exit(1)
