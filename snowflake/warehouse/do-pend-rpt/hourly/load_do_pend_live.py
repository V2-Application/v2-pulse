"""DO PEND RPT hourly top-up: read what changed in SAP PRD since the nightly closing (CD = max CLOSING_DATE of
PULSE.DO_PEND_LINES) and rebuild PULSE.DO_PEND_LINES_LIVE via PULSE.SP_REFRESH_DO_PEND_LIVE.

SAP reads (all read-only, DH24 / DW01 only, small):
  ZWM_HU_BIN  HHT scans after CD - incremental by ERDAT + UZEIT (re-reads the last 15 min), merged by table key
  LTAP        TO lines into V04 confirmed after CD - incremental by TANUM, merged by TANUM + TAPOS
  LTAP        V04 -> V11 moves after CD (full re-read, small)
  LIKP        DOs created or PGI'd after CD (full re-read, small)
  ZSTODO_DATA DO -> STO / final store for DOs created after CD (full re-read, small)
Usage: python load_do_pend_live.py          (task: hourly 07:30-22:30 IST)
"""
import datetime as dt
import os
import sys
import time
import traceback
import urllib.error

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
from build_bin_art_report import connect  # noqa: E402  key-pair Snowflake login
from build_bulk_bin_report import sap_call as _sap_call  # noqa: E402  live SAP via v2-universal-mcp

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "run_log.txt")
P = "V2RETAIL.PULSE."
DCS = "('DH24','DW01')"
SAP_ROWS = 0
SAP_SECS = 0.0


def log(msg):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} [do_pend_live] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def sap(table, fields, where):
    global SAP_ROWS, SAP_SECS
    for n in range(6):
        try:
            t = time.time()
            r = _sap_call("sap_read_table", {"env": "prod", "table": table, "fields": fields, "where": where, "limit": 900000})
            break
        except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
            if n == 5:
                raise
            log(f"  SAP retry {n + 1}: {e}")
            time.sleep(5 * (n + 1))
    rows = r.get("rows")
    if rows is None:
        raise RuntimeError(f"{table}: {str(r)[:300]}")
    if r.get("row_count", len(rows)) != len(rows):
        raise RuntimeError(f"{table}: row_count {r.get('row_count')} != rows {len(rows)}")
    SAP_ROWS += len(rows)
    SAP_SECS += time.time() - t
    log(f"  SAP {table:11s} {len(rows):7d} rows {time.time() - t:5.1f}s  [{where}]")
    return [tuple((x.get(f) or "").strip() for f in fields) for x in rows]


def stage(cur, name, cols, rows):
    cur.execute(f"CREATE OR REPLACE TEMPORARY TABLE {name} ({', '.join(c + ' VARCHAR' for c in cols)})")
    for i in range(0, len(rows), 16000):
        cur.executemany(f"INSERT INTO {name} VALUES ({', '.join(['%s'] * len(cols))})", rows[i:i + 16000])


def main():
    t0 = time.time()
    conn = connect()
    cur = conn.cursor()
    cur.execute("USE SCHEMA V2RETAIL.PULSE")
    cur.execute("SELECT MAX(CLOSING_DATE) FROM V2RETAIL.PULSE.DO_PEND_LINES")
    cd = cur.fetchone()[0]
    today = dt.date.today()
    cds = cd.strftime("%Y%m%d")
    log(f"Run started, closing {cd:%d-%m-%Y}")
    if (today - cd).days > 7:
        raise RuntimeError(f"closing {cd} is more than 7 days old - nightly SAP load broken, top-up skipped")

    # keep only rows after the current closing
    cur.execute(f"DELETE FROM {P}DOPL_LIVE_SCAN WHERE ERDAT <= %s", (cds,))
    cur.execute(f"DELETE FROM {P}DOPL_LIVE_TO WHERE QDATU <= %s", (cds,))

    # 1. HHT scans (ZWM_HU_BIN), per day after CD, from the last UZEIT loaded - 15 min
    sf = ["VBELN", "SAP_HU", "EXIDV", "POSNR", "HHT_USER", "MATNR", "LGPLA", "MENGE", "ERDAT", "UZEIT", "STDATE", "STTIME"]
    d = cd + dt.timedelta(days=1)
    scans = []
    while d <= today:
        ds = d.strftime("%Y%m%d")
        cur.execute(f"SELECT MAX(UZEIT), MAX(LOADED_AT) FROM {P}DOPL_LIVE_SCAN WHERE ERDAT = %s", (ds,))
        mu, la = cur.fetchone()
        if mu and d < today and la and la.date() > d:
            d += dt.timedelta(days=1)   # that day was already read after it ended
            continue
        frm = "000000"
        if mu:
            x = dt.datetime.combine(d, dt.datetime.strptime(mu, "%H%M%S").time()) - dt.timedelta(minutes=15)
            frm = "000000" if x.date() < d else x.strftime("%H%M%S")
        # 3-hour windows keep each SAP answer small on the first read of a day
        h = int(frm[:2])
        while h < 24:
            lo = max(frm, f"{h:02d}0000")
            hi = f"{h + 3:02d}0000" if h + 3 < 24 else "240000"
            scans += sap("ZWM_HU_BIN", sf, f"ERDAT = '{ds}' AND UZEIT >= '{lo}' AND UZEIT < '{hi}'")
            h += 3
        d += dt.timedelta(days=1)
    stage(cur, "STG_SCAN", sf, scans)
    cur.execute(f"""MERGE INTO {P}DOPL_LIVE_SCAN t USING (SELECT * FROM STG_SCAN QUALIFY ROW_NUMBER() OVER
                      (PARTITION BY VBELN, SAP_HU, EXIDV, POSNR ORDER BY ERDAT DESC, UZEIT DESC) = 1) s
                    ON t.VBELN = s.VBELN AND t.SAP_HU = s.SAP_HU AND t.EXIDV = s.EXIDV AND t.POSNR = s.POSNR
                    WHEN MATCHED THEN UPDATE SET HHT_USER = s.HHT_USER, MATNR = s.MATNR, LGPLA = s.LGPLA,
                         MENGE = TRY_TO_NUMBER(s.MENGE, 18, 3), ERDAT = s.ERDAT, UZEIT = s.UZEIT, STDATE = s.STDATE,
                         STTIME = s.STTIME, LOADED_AT = CURRENT_TIMESTAMP()::TIMESTAMP_NTZ
                    WHEN NOT MATCHED THEN INSERT VALUES (s.VBELN, s.SAP_HU, s.EXIDV, s.POSNR, s.HHT_USER, s.MATNR, s.LGPLA,
                         TRY_TO_NUMBER(s.MENGE, 18, 3), s.ERDAT, s.UZEIT, s.STDATE, s.STTIME, CURRENT_TIMESTAMP()::TIMESTAMP_NTZ)""")

    # 2. TO lines into V04 after CD (new DO lines), incremental by TANUM
    tf = ["TANUM", "TAPOS", "WERKS", "VLTYP", "VLPLA", "NLTYP", "MATNR", "VSOLM", "QDATU", "VBELN"]
    cur.execute(f"SELECT MAX(TANUM) FROM {P}DOPL_LIVE_TO")
    mt = cur.fetchone()[0]
    w = f"LGNUM = 'V2R' AND QDATU > '{cds}' AND NLTYP = 'V04' AND WERKS IN {DCS}"
    tos = sap("LTAP", tf, w + (f" AND TANUM > '{mt}'" if mt else ""))
    stage(cur, "STG_TO", tf, tos)
    cur.execute(f"""MERGE INTO {P}DOPL_LIVE_TO t USING (SELECT * FROM STG_TO) s ON t.TANUM = s.TANUM AND t.TAPOS = s.TAPOS
                    WHEN MATCHED THEN UPDATE SET VSOLM = TRY_TO_NUMBER(s.VSOLM, 18, 3), QDATU = s.QDATU, LOADED_AT = CURRENT_TIMESTAMP()::TIMESTAMP_NTZ
                    WHEN NOT MATCHED THEN INSERT VALUES (s.TANUM, s.TAPOS, s.WERKS, s.VLTYP, s.VLPLA, s.NLTYP, s.MATNR,
                         TRY_TO_NUMBER(s.VSOLM, 18, 3), s.QDATU, s.VBELN, CURRENT_TIMESTAMP()::TIMESTAMP_NTZ)""")

    # 3-5. small full re-reads
    for tbl, sapt, fields, where, num in [
        ("DOPL_LIVE_V11", "LTAP", ["VLPLA", "MATNR", "VSOLM", "QDATU", "WERKS"],
         f"LGNUM = 'V2R' AND QDATU > '{cds}' AND VLTYP = 'V04' AND NLTYP = 'V11' AND WERKS IN {DCS}", "VSOLM"),
        ("DOPL_LIVE_LIKP", "LIKP", ["VBELN", "VSTEL", "KUNNR", "ERDAT", "WBSTK", "WADAT_IST"],
         f"VSTEL IN {DCS} AND ( ERDAT > '{cds}' OR WADAT_IST > '{cds}' )", None),
        ("DOPL_LIVE_ZSTODO", "ZSTODO_DATA", ["VBELN", "EBELN", "ZPLANT", "LIFNR", "ERDAT"],
         f"LIFNR IN {DCS} AND ERDAT > '{cds}'", None),
    ]:
        rows = sap(sapt, fields, where)
        stage(cur, "STG_X", fields, rows)
        sel = ", ".join(f"TRY_TO_NUMBER({f}, 18, 3)" if f == num else f for f in fields)
        cur.execute("BEGIN")
        cur.execute(f"DELETE FROM {P}{tbl}")
        cur.execute(f"INSERT INTO {P}{tbl} SELECT {sel}, CURRENT_TIMESTAMP()::TIMESTAMP_NTZ FROM STG_X")
        cur.execute("COMMIT")

    sap_at = dt.datetime.now().strftime("%d-%m %H:%M")
    t1 = time.time()
    cur.execute("CALL V2RETAIL.PULSE.SP_REFRESH_DO_PEND_LIVE(%s)", (sap_at,))
    res = cur.fetchone()[0]
    log(f"  SP {time.time() - t1:.0f}s: {res}")
    cur.execute(f"INSERT INTO {P}DOPL_LIVE_RUN VALUES (CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ, %s, %s, %s, %s)",
                (cd, round(SAP_SECS, 1), SAP_ROWS, res))
    log(f"Run OK in {time.time() - t0:.0f}s (SAP {SAP_SECS:.0f}s, {SAP_ROWS} rows)")
    conn.close()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("Run FAILED\n" + traceback.format_exc())
        sys.exit(1)
