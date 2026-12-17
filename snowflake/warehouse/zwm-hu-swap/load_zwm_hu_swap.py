"""Load SAP PROD ZWM_HU_SWAP (HU swap log) into Snowflake V2RETAIL.BRONZE.ZWM_HU_SWAP.

Full reload every run (table is small and rows get updated after creation, e.g. NEW_STO/NEW_DO filled later),
pulled month by month on HU_CR_ON through the v2-universal-mcp sap_read_table tool, then swapped in atomically.
Usage: python load_zwm_hu_swap.py
"""
import datetime as dt
import os
import sys
import traceback

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
from build_bin_art_report import connect  # noqa: E402  (shared key-pair Snowflake login)
from build_bulk_bin_report import sap_call  # noqa: E402  (live SAP via v2-universal-mcp HTTP)

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "run_log.txt")
TARGET = "V2RETAIL.BRONZE.ZWM_HU_SWAP"
STAGE = "V2RETAIL.BRONZE.ZWM_HU_SWAP_STAGE"
FIELDS = ["MANDT", "EXIDV_OLD", "VEMNG_OLD", "EXIDV_NEW", "VEMNG_NEW", "HU_CR_ON", "HU_CR_AT", "HU_CR_BY",
          "SOURCE", "OLD_DES", "NEW_DES", "VIA", "OLD_STO", "OLD_DO", "OLD_HU_UNASSIGN", "OLD_HU_DEL",
          "OLD_TO_REV", "NEW_STO", "NEW_DO", "NEW_TO", "NEW_HU_ASSIGN", "EXT_HU"]
START = dt.date(2025, 1, 1)   # earliest HU_CR_ON in PROD is 2026-03; older months come back empty
PAGE = 20000
BATCH = "local-" + dt.datetime.now().strftime("%Y%m%d%H%M%S")


def log(msg):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def pull(where):
    rows, offset = [], 0
    while True:
        res = sap_call("sap_read_table", {"table": "ZWM_HU_SWAP", "env": "prod", "fields": FIELDS,
                                           "where": where, "limit": PAGE, "offset": offset})
        rows += res["rows"]
        if len(res["rows"]) < PAGE:
            return rows
        offset += PAGE


def months():
    d, today = START, dt.date.today()
    while d <= today:
        nxt = dt.date(d.year + (d.month == 12), d.month % 12 + 1, 1)
        yield d, nxt
        d = nxt


def main():
    rows = pull("HU_CR_ON = '00000000' OR HU_CR_ON = ''")
    for a, b in months():
        rows += pull(f"HU_CR_ON >= '{a:%Y%m%d}' AND HU_CR_ON < '{b:%Y%m%d}'")
    data = [tuple(r[f].strip() for f in FIELDS) for r in rows]
    keys = {(d[0], d[1]) for d in data}
    if len(keys) != len(data):
        raise RuntimeError(f"duplicate keys: {len(data)} rows, {len(keys)} unique MANDT+EXIDV_OLD")
    if not data:
        raise RuntimeError("SAP returned 0 rows - refusing to empty the Snowflake table")

    # same layout as the central rfc-api TableDump loader (GOLD.RFC_MASTER LOAD_SAP_ZWM_HU_SWAP):
    # every SAP column TEXT + _LOADED_AT/_BATCH_ID/_SOURCE_SYSTEM/_BUSINESS_DATE
    cols = ", ".join(f"{f} VARCHAR" for f in FIELDS)
    conn = connect()
    cur = conn.cursor()
    cur.execute(f"CREATE TABLE IF NOT EXISTS {TARGET} ({cols}, _LOADED_AT TIMESTAMP_LTZ, _BATCH_ID VARCHAR, _SOURCE_SYSTEM VARCHAR, _BUSINESS_DATE DATE)")
    cur.execute(f"CREATE OR REPLACE TABLE {STAGE} ({cols}, _LOADED_AT TIMESTAMP_LTZ, _BATCH_ID VARCHAR, "
                f"_SOURCE_SYSTEM VARCHAR, _BUSINESS_DATE DATE)")
    ph = ", ".join(["%s"] * len(FIELDS))
    for i in range(0, len(data), 5000):
        cur.executemany(f"INSERT INTO {STAGE} ({', '.join(FIELDS)}, _LOADED_AT, _BATCH_ID, _SOURCE_SYSTEM, _BUSINESS_DATE) "
                        f"VALUES ({ph}, CURRENT_TIMESTAMP(), %s, 'SAP_PROD', CURRENT_DATE())", [d + (BATCH,) for d in data[i:i + 5000]])
    cur.execute(f"ALTER TABLE {TARGET} SWAP WITH {STAGE}")
    cur.execute(f"DROP TABLE {STAGE}")
    cur.execute(f"COMMENT ON TABLE {TARGET} IS 'SAP PROD ZWM_HU_SWAP (HU swap log: old HU -> new HU, old/new STO/DO/TO). "
                f"Full reload daily. Catalog: GOLD.RFC_MASTER LOAD_SAP_ZWM_HU_SWAP (TableDump); interim loader "
                f"Desktop/ZWM_HU_SWAP/load_zwm_hu_swap.py on anupam.singh PC. Key MANDT+EXIDV_OLD.'")
    n, mx = cur.execute(f"SELECT COUNT(*), MAX(HU_CR_ON) FROM {TARGET}").fetchone()
    log(f"OK {TARGET}: {n} rows, max HU_CR_ON {mx}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("FAILED\n" + traceback.format_exc())
        sys.exit(1)
