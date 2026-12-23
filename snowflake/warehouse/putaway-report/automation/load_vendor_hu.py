"""Live-SAP load of ZVND_HU (vendor-packed HUs / cartons per PO) into V2RETAIL.GOLD.VND_HU_SAP.

Used by the RDC GRC DAY WISE dashboard (b3e9d62b) to show, PO wise, whether the vendor packed the PO in HUs
(PO has rows in ZVND_HU) and whether the RDC did the GRC scan on those vendor HUs or in crates
(ZWM_ITEM_PUTWAY.CRATE, see GOLD.V_RDC_GRC_PO_HU_MODE).
ZVND_HU is not in Snowflake bronze. Full reload from 01-04-2026 by creation month, swapped in atomically.
Run: python load_vendor_hu.py   (Windows task GRC-Vendor-HU-Refresh, every 2 h)
"""
import csv
import datetime as dt
import os
import sys
import tempfile
import time
import traceback
import urllib.error

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
from build_bin_art_report import connect  # noqa: E402  (shared key-pair Snowflake login)
from build_bulk_bin_report import sap_call as _sap_call  # noqa: E402  (live SAP via v2-universal-mcp HTTP)

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "run_log_vendor_hu.txt")
START = dt.date(2026, 4, 1)
TABLE = "V2RETAIL.GOLD.VND_HU_SAP"
FIELDS = ["EXT_HU", "PO_NO", "VENDOR_CODE", "ARTICLE_NO", "QUANTITY", "CREATION_DATE", "CREATION_TIME",
          "CREATION_USER", "ASN_INB_NO", "BOX_NO"]


def log(msg):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def sap_call(tool, args, tries=6):
    for n in range(tries):
        try:
            return _sap_call(tool, args)
        except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
            if n == tries - 1 or isinstance(e, urllib.error.HTTPError):
                raise
            log(f"  SAP call retry {n + 1}: {e}")
            time.sleep(5 * (n + 1))


def months():
    d = START.replace(day=1)
    today = dt.date.today()
    while d <= today:
        yield d.strftime("%Y%m")
        d = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)


def pull():
    rows = []
    for m in months():
        res = sap_call("sap_read_table", {"env": "prod", "table": "ZVND_HU", "fields": FIELDS,
                                          "where": f"CREATION_DATE LIKE '{m}%'", "limit": 900000})
        got = res.get("rows", [])
        if res.get("row_count", len(got)) != len(got):
            raise RuntimeError(f"{m}: row_count {res.get('row_count')} != rows {len(got)}")
        log(f"  {m}: {len(got)} vendor HU lines")
        rows += [tuple((r.get(f) or "").strip() for f in FIELDS) for r in got]
    return rows


def main():
    t0 = time.time()
    log("Run started")
    try:
        rows = pull()
        if len(rows) < 10000:
            raise RuntimeError(f"SAP returned only {len(rows)} lines - not swapping")
        conn = connect()
        cur = conn.cursor()
        cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
        cur.execute("USE SCHEMA V2RETAIL.GOLD")
        stage = TABLE + "_STAGE"
        cols = ", ".join(f"{f} VARCHAR" for f in FIELDS)
        cur.execute(f"CREATE OR REPLACE TABLE {stage} ({cols}, LOADED_AT TIMESTAMP_NTZ DEFAULT "
                    f"CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ)")
        fn = os.path.join(tempfile.gettempdir(), "vnd_hu_sap.csv")
        with open(fn, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(rows)
        cur.execute(f"PUT 'file://{fn.replace(os.sep, '/')}' @%VND_HU_SAP_STAGE OVERWRITE=TRUE")
        cur.execute(f"COPY INTO {stage} ({', '.join(FIELDS)}) FROM @%VND_HU_SAP_STAGE "
                    "FILE_FORMAT=(TYPE=CSV FIELD_OPTIONALLY_ENCLOSED_BY='\"') PURGE=TRUE")
        cur.execute(f"SELECT COUNT(*) FROM {stage}")
        n = cur.fetchone()[0]
        if n != len(rows):
            raise RuntimeError(f"COPY loaded {n}/{len(rows)}")
        cur.execute(f"CREATE TABLE IF NOT EXISTS {TABLE} LIKE {stage}")
        cur.execute(f"ALTER TABLE {TABLE} SWAP WITH {stage}")
        cur.execute(f"DROP TABLE {stage}")
        for role in ("DATA_PLATFORM_ADMIN", "PULSE_SVC_ROLE"):
            cur.execute(f"GRANT SELECT ON TABLE {TABLE} TO ROLE {role}")
        conn.close()
        log(f"Run OK: {len(rows)} vendor HU lines loaded in {time.time() - t0:.0f}s")
    except Exception:
        log("Run FAILED\n" + traceback.format_exc())
        sys.exit(1)


if __name__ == "__main__":
    main()
