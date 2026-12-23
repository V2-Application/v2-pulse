"""Load SAP PROD ZDISC_ARTL (C-article / discount article list, key MANDT+WERKS+MATNR+EAN11) into
Snowflake V2RETAIL.BRONZE.ZDISC_ARTL. Feeds the V2Pulse "C-ARTICLE REPORT" (PULSE.V_CO_C_ARTICLE_*).

Full reload every run (rows are re-flagged / re-versioned in place). ~4-5M rows, so it is pulled plant by plant
(WERKS from SAP T001W) in parallel through the v2-universal-mcp sap_read_table tool, written to a gzip CSV,
PUT + COPY into a stage table, then swapped in atomically. Refuses to swap if SAP returns 0 rows.
Usage: python load_zdisc_artl.py [--rebuild-only]
"""
import csv
import datetime as dt
import gzip
import os
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
from build_bin_art_report import connect  # noqa: E402  (shared key-pair Snowflake login)
from build_bulk_bin_report import sap_call as _sap_call  # noqa: E402  (live SAP via v2-universal-mcp HTTP)

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "run_log.txt")
CSV = os.path.join(HERE, "zdisc_artl.csv.gz")
TARGET = "V2RETAIL.BRONZE.ZDISC_ARTL"
STAGE = "V2RETAIL.BRONZE.ZDISC_ARTL_STAGE"
FIELDS = ["MANDT", "WERKS", "MATNR", "EAN11", "UDATE", "ZFLAG", "ERNAME", "ERDAT", "DISPER", "DISPER1", "VERSION",
          "SERIAL_NO", "CAMPAIGN_TYP", "DISCOUNT_TYP"]
PAGE = 50000
THREADS = 8
BATCH = "local-" + dt.datetime.now().strftime("%Y%m%d%H%M%S")


def log(msg):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def sap_call(tool, args, tries=4):
    for i in range(tries):   # the MCP worker link drops now and then (SSL WRONG_VERSION_NUMBER / resets)
        try:
            return _sap_call(tool, args)
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(5 * (i + 1))


def plants():
    res = sap_call("sap_read_table", {"table": "T001W", "env": "prod", "fields": ["WERKS"], "limit": 20000})
    return sorted({r["WERKS"].strip() for r in res["rows"]})


def pull(where):
    rows, offset = [], 0
    while True:
        res = sap_call("sap_read_table", {"table": "ZDISC_ARTL", "env": "prod", "fields": FIELDS, "where": where,
                                           "limit": PAGE, "offset": offset})
        rows += [tuple(r[f].strip() for f in FIELDS) for r in res["rows"]]
        if len(res["rows"]) < PAGE:
            return rows
        offset += PAGE


def main():
    t0 = time.time()
    werks = plants()
    data = []
    with ThreadPoolExecutor(THREADS) as ex:
        for w, rows in zip(werks, ex.map(lambda w: pull(f"WERKS = '{w}'"), werks)):
            data += rows
    if not data:
        raise RuntimeError("SAP returned 0 rows - refusing to empty the Snowflake table")
    log(f"pulled {len(data)} rows from {len(werks)} plants in {time.time() - t0:.0f}s")

    with gzip.open(CSV, "wt", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(d + (BATCH,) for d in data)

    # same layout as the central rfc-api TableDump loader: every SAP column TEXT + audit columns
    cols = ", ".join(f"{f} VARCHAR" for f in FIELDS)
    audit = "_LOADED_AT TIMESTAMP_LTZ, _BATCH_ID VARCHAR, _SOURCE_SYSTEM VARCHAR, _BUSINESS_DATE DATE"
    conn = connect()
    cur = conn.cursor()
    cur.execute(f"CREATE TABLE IF NOT EXISTS {TARGET} ({cols}, {audit})")
    cur.execute(f"CREATE OR REPLACE TABLE {STAGE} ({cols}, {audit})")
    cur.execute(f"REMOVE @~/zdisc_artl/")
    cur.execute(f"PUT 'file://{CSV.replace(os.sep, '/')}' @~/zdisc_artl/ OVERWRITE=TRUE AUTO_COMPRESS=FALSE")
    sel = ", ".join(f"${i + 1}" for i in range(len(FIELDS)))
    cur.execute(f"COPY INTO {STAGE} FROM (SELECT {sel}, CURRENT_TIMESTAMP(), ${len(FIELDS) + 1}, 'SAP_PROD', CURRENT_DATE() "
                f"FROM @~/zdisc_artl/) FILE_FORMAT=(TYPE=CSV FIELD_OPTIONALLY_ENCLOSED_BY='\"' COMPRESSION=GZIP "
                f"EMPTY_FIELD_AS_NULL=FALSE) PURGE=TRUE")
    n = cur.execute(f"SELECT COUNT(*) FROM {STAGE}").fetchone()[0]
    if n != len(data):
        raise RuntimeError(f"stage has {n} rows, pulled {len(data)} - not swapping")
    cur.execute(f"ALTER TABLE {TARGET} SWAP WITH {STAGE}")
    cur.execute(f"DROP TABLE {STAGE}")
    cur.execute(f"GRANT SELECT ON TABLE {TARGET} TO ROLE PROGRAMMER_DEV_ROLE")   # owner of GOLD.C_ARTICLE
    cur.execute(f"COMMENT ON TABLE {TARGET} IS 'SAP PROD ZDISC_ARTL (C-article / discount article list, plant x article x EAN). "
                f"Full reload daily. Interim loader Desktop/C-ARTICLE REPORT/automation/load_zdisc_artl.py on anupam.singh PC. "
                f"Feeds PULSE.V_CO_C_ARTICLE_*.'")
    n, mx = cur.execute(f"SELECT COUNT(*), MAX(UDATE) FROM {TARGET}").fetchone()
    os.remove(CSV)
    log(f"OK {TARGET}: {n} rows, max UDATE {mx}, {time.time() - t0:.0f}s")

    rebuild()


def load_wrf1(cur):
    """24-11-2026: live SAP WRF1 store status (SPGR1 '01' = inactive store, user) -> GOLD.STORE_SPGR1_LIVE
    (BRONZE.WRF1 lags: HX13 missing on 24-11). Feeds the 'Inactive store stock' tab (ROW_KIND 'INACT STK')."""
    # 24-11 (user: "add the closing data of stores"): WRF1.SCHLD (closing date) is blank in SAP, so closing =
    # SPDAB (site blocked from) + last sale day (BRONZE.DAY_WISE_ST_VAR_SALE, SALE_Q > 0) of each inactive plant.
    rows = sap_call("sap_read_table", {"table": "WRF1", "env": "prod", "fields": ["LOCNR", "SPGR1", "SPDAB", "SCHLD"],
                                       "limit": 20000})["rows"]
    if len(rows) < 100:
        raise RuntimeError(f"WRF1 only {len(rows)} rows")

    def d8(v):
        v = (v or "").strip()
        return f"{v[:4]}-{v[4:6]}-{v[6:]}" if len(v) == 8 and v.isdigit() and v != "00000000" and v < "99990000" else None

    cur.execute("CREATE OR REPLACE TABLE V2RETAIL.GOLD.STORE_SPGR1_LIVE (LOCNR VARCHAR, SPGR1 VARCHAR, BLOCK_FROM DATE, "
                "CLOSE_DATE DATE, LAST_SALE_DT DATE, LOADED_AT TIMESTAMP_NTZ)")
    cur.executemany("INSERT INTO V2RETAIL.GOLD.STORE_SPGR1_LIVE (LOCNR, SPGR1, BLOCK_FROM, CLOSE_DATE) VALUES (%s, %s, %s, %s)",
                    [(r["LOCNR"].strip(), (r.get("SPGR1") or "").strip(), d8(r.get("SPDAB")), d8(r.get("SCHLD"))) for r in rows])
    cur.execute("""UPDATE V2RETAIL.GOLD.STORE_SPGR1_LIVE w SET LAST_SALE_DT = s.D
                   FROM (SELECT x.ST_CD, MAX(x.DT) AS D FROM V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE x
                         JOIN V2RETAIL.GOLD.STORE_SPGR1_LIVE i ON i.LOCNR = x.ST_CD AND i.SPGR1 = '01'
                         WHERE x.SALE_Q > 0 GROUP BY 1) s
                   WHERE s.ST_CD = w.LOCNR""")
    cur.execute("UPDATE V2RETAIL.GOLD.STORE_SPGR1_LIVE SET LOADED_AT = CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ")   # IST
    n = cur.execute("SELECT COUNT_IF(SPGR1 = '01') FROM V2RETAIL.GOLD.STORE_SPGR1_LIVE").fetchone()[0]
    log(f"OK GOLD.STORE_SPGR1_LIVE: {len(rows)} plants, {n} inactive (SPGR1 01)")


def rebuild(tries=4):
    """Rebuild the Pulse serving table (statement 1 of c_article_pulse_views.sql, ~7 min); GOLD objects belong to PROGRAMMER_DEV_ROLE."""
    sql = open(os.path.join(HERE, "c_article_pulse_views.sql"), encoding="utf-8-sig").read().split(";\n")[0]
    for i in range(tries):   # fresh connection per try - the office link drops with SSL WRONG_VERSION_NUMBER now and then
        try:
            cur = connect().cursor()
            cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
            cur.execute(sql)
            n = cur.execute("SELECT COUNT(*) FROM V2RETAIL.GOLD.C_ARTICLE").fetchone()[0]
            log(f"OK V2RETAIL.GOLD.C_ARTICLE rebuilt: {n} rows")
            load_wrf1(cur)
            try:   # 22-12-2026: C-article inter store transfer (GOLD.C_ARTICLE_IST); a failure keeps the old table, rest goes on
                cur.execute("USE SCHEMA V2RETAIL.GOLD")   # COPY / temp tables need a current schema
                import c_article_ist
                c_article_ist.build(cur, log)
            except Exception as e:
                log(f"FAILED C_ARTICLE_IST (old table kept): {str(e)[:300]}")
            # 19-11-2026: day-wise C-article sale (last 30 days) + BI view
            for st in open(os.path.join(HERE, "c_article_sale_day.sql"), encoding="utf-8-sig").read().split(";\n"):
                if st.strip():
                    cur.execute(st)
            n, q = cur.execute("SELECT COUNT(*), SUM(SALE_QTY) FROM V2RETAIL.GOLD.C_ARTICLE_SALE_DAY").fetchone()
            log(f"OK V2RETAIL.GOLD.C_ARTICLE_SALE_DAY rebuilt: {n} rows, {q} units")
            return
        except Exception as e:
            if i == tries - 1:
                raise
            log(f"rebuild retry {i + 1}: {str(e)[:150]}")
            time.sleep(30)


if __name__ == "__main__":
    try:
        rebuild() if "--rebuild-only" in sys.argv else main()
    except Exception:
        log("FAILED\n" + traceback.format_exc())
        sys.exit(1)
