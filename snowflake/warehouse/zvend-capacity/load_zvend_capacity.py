"""Load SAP PROD ZVEND_CAPACITY (vendor capacity master) into Snowflake V2RETAIL.BRONZE.ZVEND_CAPACITY.

Full reload every run (small table, one row per vendor, rows get edited in place), pulled through the
v2-universal-mcp sap_read_table tool, then swapped in atomically. Feeds PULSE.V_MST_VEND_CAPACITY (V2Pulse master).
Usage: python load_zvend_capacity.py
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
TARGET = "V2RETAIL.BRONZE.ZVEND_CAPACITY"
STAGE = "V2RETAIL.BRONZE.ZVEND_CAPACITY_STAGE"
FIELDS = ["MANDT", "LIFNR", "NAME1", "ORT01", "VEND_TYPE", "VEND_RATING", "PAY_TERM", "NO_OF_EMP", "FACT_AREA",
          "NO_OF_FLOOR", "TTL_HOUSE", "TTL_JOB_WORK", "MONTH_PRD_CAP", "MOQ", "TTL_TVER_YRLY_Q", "TTL_TVER_YRLY_V",
          "TTL_TOVR_V2_Q", "TTL_TOVR_V2_V", "FAB_IN_HOUSE", "MODE_STICHING", "WH_SPACE_V2", "COST_SHEET",
          "COST_SHEET_MARGIN", "ASSOC_BRANDS", "QC_PERSON", "TT_FINL_V2_QTY", "TT_FINL_V2_VALUE", "ERDAT", "ERZET",
          "UNAME"]
PAGE = 20000
BATCH = "local-" + dt.datetime.now().strftime("%Y%m%d%H%M%S")


def log(msg):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def pull():
    rows, offset = [], 0
    while True:
        res = sap_call("sap_read_table", {"table": "ZVEND_CAPACITY", "env": "prod", "fields": FIELDS,
                                           "limit": PAGE, "offset": offset})
        rows += res["rows"]
        if len(res["rows"]) < PAGE:
            return rows
        offset += PAGE


def main():
    data = [tuple(r[f].strip() for f in FIELDS) for r in pull()]
    keys = {(d[0], d[1]) for d in data}
    if len(keys) != len(data):
        raise RuntimeError(f"duplicate keys: {len(data)} rows, {len(keys)} unique MANDT+LIFNR")
    if not data:
        raise RuntimeError("SAP returned 0 rows - refusing to empty the Snowflake table")

    # same layout as the central rfc-api TableDump loader: every SAP column TEXT + audit columns
    cols = ", ".join(f"{f} VARCHAR" for f in FIELDS)
    audit = "_LOADED_AT TIMESTAMP_LTZ, _BATCH_ID VARCHAR, _SOURCE_SYSTEM VARCHAR, _BUSINESS_DATE DATE"
    conn = connect()
    cur = conn.cursor()
    cur.execute(f"CREATE TABLE IF NOT EXISTS {TARGET} ({cols}, {audit})")
    cur.execute(f"CREATE OR REPLACE TABLE {STAGE} ({cols}, {audit})")
    ph = ", ".join(["%s"] * len(FIELDS))
    for i in range(0, len(data), 5000):
        cur.executemany(f"INSERT INTO {STAGE} ({', '.join(FIELDS)}, _LOADED_AT, _BATCH_ID, _SOURCE_SYSTEM, _BUSINESS_DATE) "
                        f"VALUES ({ph}, CURRENT_TIMESTAMP(), %s, 'SAP_PROD', CURRENT_DATE())", [d + (BATCH,) for d in data[i:i + 5000]])
    cur.execute(f"ALTER TABLE {TARGET} SWAP WITH {STAGE}")
    cur.execute(f"DROP TABLE {STAGE}")
    cur.execute(f"COMMENT ON TABLE {TARGET} IS 'SAP PROD ZVEND_CAPACITY (vendor capacity master, one row per LIFNR). "
                f"Full reload daily. Interim loader Desktop/ZVEND_CAPACITY/load_zvend_capacity.py on anupam.singh PC. "
                f"Feeds PULSE.V_MST_VEND_CAPACITY.'")
    n, mx = cur.execute(f"SELECT COUNT(*), MAX(ERDAT) FROM {TARGET}").fetchone()
    log(f"OK {TARGET}: {n} rows, max ERDAT {mx}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("FAILED\n" + traceback.format_exc())
        sys.exit(1)
