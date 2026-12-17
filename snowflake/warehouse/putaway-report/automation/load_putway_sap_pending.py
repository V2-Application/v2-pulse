"""Daily live-SAP refresh of crate putaway status for the GRC vs Putaway report.

BRONZE.ZWM_ITEM_PUTWAY is append-only by scan date, so LGPLA (bin) stays as it was on the
scan day. This pulls the lines that are STILL without a bin in live SAP ZWM_ITEM_PUTWAY
(DH24 / DW01, scan date from 01-08-2026) into GOLD.PUTWAY_SAP_PENDING; the view
GOLD.V_RDC_PUTAWAY_CRATE_LINES treats every other line as putaway done.
Full reload each run, swapped in atomically; refuses to swap if SAP returns nothing.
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
PLANTS = ("DH24", "DW01")
START = dt.date(2026, 8, 1)
TABLE = "V2RETAIL.GOLD.PUTWAY_SAP_PENDING"
FIELDS = ["WERKS", "SCDAT", "EDOCNO", "POSNR", "CRATE", "MATNR"]
# 2026-11-04: BRONZE.ZWM_ITEM_PUTWAY stopped loading after SCDAT 22-10, so the last LIVE_DAYS scan days are also
# pulled in full from live SAP (incl. VND_HU = vendor HU, for the HU-wise vs without-HU PO GRC split).
LIVE_TABLE = "V2RETAIL.GOLD.PUTWAY_SAP_LIVE_LINES"
LIVE_DAYS = 35
LIVE_FIELDS = ["WERKS", "SCDAT", "EDOCNO", "POSNR", "EBELN", "XBLNR", "CRATE", "VND_HU", "MATNR", "MENGE",
               "GR_MENGE", "MBLNR", "LGPLA", "ERNAM_RFC"]


def log(msg):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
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


def months():
    d = START.replace(day=1)
    today = dt.date.today()
    while d <= today:
        yield d.strftime("%Y%m")
        d = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)


def pull():
    rows = []
    for w in PLANTS:
        for m in months():
            # RFC_READ_TABLE WHERE lines are capped at 72 chars - keep it short
            res = sap_call("sap_read_table", {"env": "prod", "table": "ZWM_ITEM_PUTWAY", "fields": FIELDS,
                                              "where": f"WERKS = '{w}' AND LGPLA = ' ' AND SCDAT LIKE '{m}%'",
                                              "limit": 500000})
            got = res.get("rows", [])
            if res.get("row_count", len(got)) != len(got):
                raise RuntimeError(f"{w} {m}: row_count {res.get('row_count')} != rows {len(got)}")
            log(f"  {w} {m}: {len(got)} pending lines")
            rows += [tuple((r.get(f) or "").strip() for f in FIELDS) for r in got]
    return rows


def pull_live():
    rows = []
    today = dt.date.today()
    for w in PLANTS:
        for n in range(LIVE_DAYS, -1, -1):
            d = (today - dt.timedelta(days=n)).strftime("%Y%m%d")
            res = sap_call("sap_read_table", {"env": "prod", "table": "ZWM_ITEM_PUTWAY", "fields": LIVE_FIELDS,
                                              "where": f"WERKS = '{w}' AND SCDAT = '{d}'", "limit": 500000})
            got = res.get("rows", [])
            if res.get("row_count", len(got)) != len(got):
                raise RuntimeError(f"{w} {d}: row_count {res.get('row_count')} != rows {len(got)}")
            rows += [tuple((r.get(f) or "").strip() for f in LIVE_FIELDS) for r in got]
        log(f"  {w}: live lines last {LIVE_DAYS} days = {sum(1 for r in rows if r[0] == w)}")
    return rows


def load_live(cur):
    import csv, tempfile
    rows = pull_live()
    if len(rows) < 1000:
        raise RuntimeError(f"live SAP returned only {len(rows)} lines - not swapping")
    stage = LIVE_TABLE + "_STAGE"
    cols = ", ".join(f"{f} VARCHAR" for f in LIVE_FIELDS)
    cur.execute(f"CREATE OR REPLACE TABLE {stage} ({cols}, LOADED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP())")
    fn = os.path.join(tempfile.gettempdir(), "putway_sap_live_lines.csv")
    with open(fn, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)
    cur.execute("USE SCHEMA V2RETAIL.GOLD")
    cur.execute(f"PUT 'file://{fn.replace(os.sep, '/')}' @%PUTWAY_SAP_LIVE_LINES_STAGE OVERWRITE=TRUE")
    cur.execute(f"COPY INTO {stage} ({', '.join(LIVE_FIELDS)}) FROM @%PUTWAY_SAP_LIVE_LINES_STAGE "
                "FILE_FORMAT=(TYPE=CSV FIELD_OPTIONALLY_ENCLOSED_BY='\"') PURGE=TRUE")
    cur.execute(f"SELECT COUNT(*) FROM {stage}")
    n = cur.fetchone()[0]
    if n != len(rows):
        raise RuntimeError(f"COPY loaded {n}/{len(rows)}")
    cur.execute(f"CREATE TABLE IF NOT EXISTS {LIVE_TABLE} LIKE {stage}")
    cur.execute(f"ALTER TABLE {LIVE_TABLE} SWAP WITH {stage}")
    cur.execute(f"DROP TABLE {stage}")
    for role in ("DATA_PLATFORM_ADMIN", "PULSE_SVC_ROLE"):
        cur.execute(f"GRANT SELECT ON TABLE {LIVE_TABLE} TO ROLE {role}")
    log(f"Live lines OK: {len(rows)} lines loaded into {LIVE_TABLE}")


RATE_SQL = """INSERT INTO V2RETAIL.GOLD.GRC_PUTAWAY_RATE (SRC, KEY1, ARTICLE, RATE, LOADED_AT)
WITH po AS (SELECT DISTINCT PO FROM V2RETAIL.GOLD.V_RDC_PUTAWAY_CRATE_LINES WHERE PO IS NOT NULL
            AND PO NOT IN (SELECT KEY1 FROM V2RETAIL.GOLD.GRC_PUTAWAY_RATE WHERE SRC = 'PO')),
ga AS (SELECT DISTINCT g.WERKS, LTRIM(g.ARTICLE, '0') ARTICLE FROM V2RETAIL.GOLD.RDC_STORE_GRT_PUTAWAY_LINES g
       WHERE NOT EXISTS (SELECT 1 FROM V2RETAIL.GOLD.GRC_PUTAWAY_RATE x WHERE x.SRC = 'MAP' AND x.KEY1 = g.WERKS
                         AND x.ARTICLE = LTRIM(g.ARTICLE, '0')))
SELECT 'PO', e.EBELN, LTRIM(e.MATNR, '0'), MAX(e.NETPR / NULLIF(e.PEINH, 0))::NUMBER(18,4), CURRENT_TIMESTAMP()
FROM V2RETAIL.BRONZE.EKPO e JOIN po ON po.PO = e.EBELN GROUP BY 1, 2, 3
UNION ALL
SELECT 'MAP', m.BWKEY, LTRIM(m.MATNR, '0'), MAX(m.VERPR / NULLIF(m.PEINH, 0))::NUMBER(18,4), CURRENT_TIMESTAMP()
FROM V2RETAIL.BRONZE.MBEW m JOIN ga ON ga.WERKS = m.BWKEY AND ga.ARTICLE = LTRIM(m.MATNR, '0')
WHERE COALESCE(m.BWTAR, '') = '' GROUP BY 1, 2, 3"""


def refresh_rates(cur):
    """18-11-2026: value on the GRC vs Putaway dashboard - add rates of new POs (EKPO net price) and new
    store-GRT articles (RDC MAP) to GOLD.GRC_PUTAWAY_RATE, read by PULSE.V_WM_GRC_VS_PUTAWAY_LINES."""
    cur.execute(RATE_SQL)
    log(f"Rates added: {cur.rowcount}")


LTAP_TABLE = "V2RETAIL.GOLD.PUTWAY_LTAP_CONFIRMED"
LTAP_SQL = f"""INSERT OVERWRITE INTO {LTAP_TABLE}
SELECT WERKS, LTRIM(VLPLA,'0') PO, LTRIM(WENUM,'0') GRC_NO, LTRIM(MATNR,'0') ART,
       SUM(TRY_TO_DECIMAL(NISTA,18,3)) LTAP_QTY, MAX(NLPLA) LTAP_BIN, MAX(QDATU) LTAP_DATE, COUNT(*) TO_LINES,
       CURRENT_TIMESTAMP()::TIMESTAMP_NTZ LOADED_AT
FROM V2RETAIL.BRONZE.LTAP
WHERE LGNUM = 'V2R' AND VLTYP = 'V01' AND PQUIT = 'X' AND WERKS IN ('DH24','DW01') AND QDATU >= '20260701'
  AND NULLIF(TRIM(WENUM),'') IS NOT NULL
GROUP BY 1, 2, 3, 4"""


def refresh_ltap(cur):
    """18-11-2026: LTAP fallback - confirmed V01->bin TOs per RDC+PO+GRC+article. GOLD.V_RDC_PUTAWAY_CRATE_LINES
    marks a pending crate line done when these cover it (ZWM_ITEM_PUTWAY.LGPLA not updated, e.g. PO 5100139440)."""
    cur.execute(LTAP_SQL)
    log(f"LTAP confirmed rows: {cur.rowcount}")


def main():
    t0 = time.time()
    log("Run started")
    try:
        rows = pull()
        if not rows:
            raise RuntimeError("SAP returned 0 pending lines - not swapping")
        conn = connect()
        cur = conn.cursor()
        cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")   # owner of GOLD objects
        stage = TABLE + "_STAGE"
        cur.execute(f"CREATE OR REPLACE TABLE {stage} (WERKS VARCHAR, SCDAT VARCHAR, EDOCNO VARCHAR, POSNR VARCHAR, "
                    f"CRATE VARCHAR, MATNR VARCHAR, LOADED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP())")
        for i in range(0, len(rows), 16000):
            cur.executemany(f"INSERT INTO {stage} (WERKS, SCDAT, EDOCNO, POSNR, CRATE, MATNR) "
                            f"VALUES (%s, %s, %s, %s, %s, %s)", rows[i:i + 16000])
        cur.execute(f"CREATE TABLE IF NOT EXISTS {TABLE} LIKE {stage}")
        cur.execute(f"ALTER TABLE {TABLE} SWAP WITH {stage}")
        cur.execute(f"DROP TABLE {stage}")
        for role in ("DATA_PLATFORM_ADMIN", "PULSE_SVC_ROLE"):
            cur.execute(f"GRANT SELECT ON TABLE {TABLE} TO ROLE {role}")
        try:
            load_live(cur)
        except Exception:
            log("Live lines FAILED (previous live table kept)\n" + traceback.format_exc())
        try:
            refresh_rates(cur)
        except Exception:
            log("Rate refresh FAILED (old rates kept)\n" + traceback.format_exc())
        try:
            refresh_ltap(cur)
        except Exception:
            log("LTAP refresh FAILED (previous LTAP table kept)\n" + traceback.format_exc())
        conn.close()
        log(f"Run OK: {len(rows)} pending lines loaded in {time.time() - t0:.0f}s")
    except Exception:
        log("Run FAILED\n" + traceback.format_exc())
        sys.exit(1)


if __name__ == "__main__":
    main()
