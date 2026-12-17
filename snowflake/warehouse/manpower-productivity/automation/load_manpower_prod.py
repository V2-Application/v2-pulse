r"""MANPOWER PRODUCTIVITY SUMMARY (user 20-11-2026, Pulse WAREHOUSE > REPORTS > CENTRAL REPORTS).
Source = the central DC daily Excel "CENTRAL PROCESS WISE-MANPOWER- DETILED REPORT -<date>.xlsx" (newest one on the
Desktop or in this folder's inbox\). Month sheet(s) = one row per employee x day: dept, sub dept, process, sub process,
benchmark (per 8 h), BGT done qty (= benchmark x worked hours / 8), TD done qty. BECHMARK sheet = process benchmark master.
Upserts by DATE into V2RETAIL.GOLD.WM_MANPOWER_PROD (history kept), replaces GOLD.WM_MANPOWER_BENCHMARK, (re)creates
PULSE.V_WM_MANPOWER_PROD. Usage: python load_manpower_prod.py [file.xlsx]"""
import datetime as dt
import glob
import os
import sys

import openpyxl

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "run_log.txt")
PATTERN = "CENTRAL PROCESS WISE-MANPOWER*.xls*"
SEARCH = [os.path.join(HERE, "..", "inbox"), r"C:\Users\anupam.singh\Desktop"]
T = "V2RETAIL.GOLD.WM_MANPOWER_PROD"
TB = "V2RETAIL.GOLD.WM_MANPOWER_BENCHMARK"
# (column, excel header index, type)
COLS = [("WORK_DATE", 1, "DATE"), ("EMP_TYPE", 2, "T"), ("OLD_NEW", 3, "T"), ("DESIG", 4, "T"), ("EMP_NAME", 5, "T"),
        ("EMP_CODE", 6, "T"), ("EMPLOYMENT_TYPE", 7, "T"), ("REPORTING_PERSON", 9, "T"), ("REPORTING_ECODE", 10, "T"),
        ("SHIFT", 11, "T"), ("PRESENT_TIME", 14, "TIME"), ("RELIEVING_TIME", 15, "TIME"), ("WORK_HRS", 17, "HRS"),
        ("DEPARTMENT", 19, "T"), ("SUB_DEPARTMENT", 20, "T"), ("GOODS_DIV", 21, "T"), ("PROCESS", 22, "T"),
        ("SUB_PROCESS", 23, "T"), ("MP_AGEING", 24, "N"), ("TABLE_BIN", 25, "T"), ("BGT_QTY", 26, "N"), ("BENCHMARK", 27, "N"),
        ("ZONE_SORT_SAP_QTY", 28, "N"), ("ZONE_REVERSE_QTY", 29, "N"), ("PICKING_TYPE", 30, "T"), ("NEW_MP_TD", 31, "T"),
        ("TD_DONE_QTY", 32, "N"), ("MTD_DONE_QTY", 33, "N"), ("REMARKS", 37, "T")]


def log(msg):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def newest():
    files = [f for d in SEARCH for f in glob.glob(os.path.join(d, PATTERN)) if not os.path.basename(f).startswith("~$")]
    if not files:
        raise SystemExit("no manpower Excel found")
    return max(files, key=os.path.getmtime)


def clean(v, typ):
    if isinstance(v, str):
        v = " ".join(v.split())
        if v in ("", "-", ".", "#VALUE!", "#N/A", "#REF!", "#DIV/0!"):
            return None
    if v is None:
        return None
    if typ == "DATE":
        return v.date() if isinstance(v, dt.datetime) else (v if isinstance(v, dt.date) else None)
    if typ == "TIME":
        return v.strftime("%H:%M") if isinstance(v, (dt.time, dt.datetime)) else str(v)
    if typ == "HRS":
        return round(v.total_seconds() / 3600, 2) if isinstance(v, dt.timedelta) else (float(v) if isinstance(v, (int, float)) else None)
    if typ == "N":
        if isinstance(v, (int, float)):
            return float(v)
        try:
            return float(str(v).replace(",", "").rstrip("%"))
        except ValueError:
            return None
    return str(v).strip().upper() if typ == "T" else v


def read(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows, bm, card = [], [], []
    for ws in wb.worksheets:
        it = ws.iter_rows(values_only=True)
        head = [str(h or "").strip().upper() for h in next(it, [])]
        if "E CODE" in head and "TD DONE QTY" in head:
            for r in it:
                r = list(r) + [None] * 40
                rec = [clean(r[i], t) for _, i, t in COLS]
                if rec[0] and rec[5]:
                    rows.append(rec)
        elif ws.title.strip().upper().startswith("CARD NO"):   # employee card master (name / desig / dept)
            for r in it:
                r = list(r) + [None] * 8
                if r[1]:
                    card.append([clean(r[1], "T"), clean(r[2], "T"), clean(r[3], "T"), clean(r[4], "DATE"), clean(r[6], "T"), clean(r[7], "T")])
        elif ws.title.strip().upper() == "BECHMARK":
            for r in it:
                r = list(r) + [None] * 8
                if r[0] and r[2] and str(r[0]).strip().upper() != "DEPT":
                    bm.append([clean(r[0], "T"), clean(r[1], "T"), clean(r[2], "T"), clean(r[3], "N"),
                               None if clean(r[3], "N") is not None else clean(r[3], "T"), clean(r[6], "T")])
    return rows, bm, card


VIEW = f"""CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_WM_MANPOWER_PROD COPY GRANTS
COMMENT = 'MANPOWER PRODUCTIVITY SUMMARY: central DC employee x day x process / sub process, done qty vs benchmark. Source: daily manpower Excel via Desktop/MANPOWER PRODUCTIVITY/automation/load_manpower_prod.py'
AS SELECT p.*,
  TO_VARCHAR(WORK_DATE, 'YYYY-MM-DD (DY)') AS WORK_DAY, TO_VARCHAR(WORK_DATE, 'YYYY-MM (MON)') AS WORK_MONTH,
  EMP_CODE || ' - ' || COALESCE(EMP_NAME, '') AS EMP,
  IFF(COALESCE(BGT_QTY, 0) > 0, 'Y', 'N') AS HAS_BENCHMARK,
  IFF(COALESCE(BGT_QTY, 0) > 0, BGT_QTY, 0) AS BGT_QTY_BM,
  IFF(COALESCE(BGT_QTY, 0) > 0, COALESCE(TD_DONE_QTY, 0), 0) AS DONE_QTY_BM,
  IFF(COALESCE(BGT_QTY, 0) > 0, COALESCE(TD_DONE_QTY, 0) - BGT_QTY, 0) AS GAP_QTY,
  ROUND(IFF(COALESCE(BGT_QTY, 0) > 0, COALESCE(TD_DONE_QTY, 0) / BGT_QTY, NULL), 4) AS PROD_PCT,
  CASE WHEN COALESCE(BGT_QTY, 0) <= 0 THEN 'NO BENCHMARK (TL / MGT / SUPPORT)'
       WHEN COALESCE(TD_DONE_QTY, 0) >= BGT_QTY THEN '1. 100% AND ABOVE'
       WHEN TD_DONE_QTY >= 0.9 * BGT_QTY THEN '2. 90-99%'
       WHEN TD_DONE_QTY >= 0.8 * BGT_QTY THEN '3. 80-89%'
       ELSE '4. BELOW 80%' END AS PROD_BAND,
  IFF(COALESCE(BGT_QTY, 0) > 0 AND COALESCE(TD_DONE_QTY, 0) < BGT_QTY, EMP_CODE || '|' || WORK_DATE, NULL) AS BELOW_KEY,
  IFF(COALESCE(BGT_QTY, 0) > 0, EMP_CODE || '|' || WORK_DATE, NULL) AS BM_KEY,
  EMP_CODE || '|' || WORK_DATE AS MP_KEY,
  (SELECT TO_VARCHAR(MAX(LOADED_AT), 'DD-MM-YYYY HH24:MI') || ' (Excel ' || TO_VARCHAR(MAX(WORK_DATE), 'DD-MM') || ')' FROM {T}) AS LAST_REFRESHED
FROM {T} p"""

# 20-11-2026 PUT01 crate scanning (ZWM_PUT01 -> ZWM_ITEM_PUTWAY, live-SAP copy GOLD.PUTWAY_SAP_LIVE_LINES 35 days, 06:40 daily);
# HHT login ERNAM_RFC = emp code (FRK some) or HHT number (not mapped to a person in SAP)
PUT01_VIEW = """CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_WM_PUT01_CRATE_SCAN COPY GRANTS
COMMENT = 'PUT01 crate scanning by HHT login per day (DH24 / DW01), from GOLD.PUTWAY_SAP_LIVE_LINES. Names from GOLD.WM_MANPOWER_CARD.'
AS WITH l AS (
  SELECT TO_DATE(SCDAT, 'YYYYMMDD') AS SCAN_DATE, WERKS, IFF(WERKS = 'DH24', 'DH24 (FRK)', 'DW01 (KOL)') AS RDC,
         COALESCE(NULLIF(LTRIM(ERNAM_RFC, '0'), ''), '(BLANK)') AS HHT_ID, EBELN AS PO, CRATE, MATNR, TRY_TO_NUMBER(MENGE, 15, 3) AS QTY, LOADED_AT
  FROM V2RETAIL.GOLD.PUTWAY_SAP_LIVE_LINES)
SELECT l.SCAN_DATE, TO_VARCHAR(l.SCAN_DATE, 'YYYY-MM-DD (DY)') AS SCAN_DAY, TO_VARCHAR(l.SCAN_DATE, 'YYYY-MM (MON)') AS SCAN_MONTH,
  l.RDC, l.HHT_ID,
  COALESCE(c.NAME, IFF(l.HHT_ID = '(BLANK)', 'NO LOGIN ON SCAN', IFF(REGEXP_LIKE(l.HHT_ID, '[0-9]+'), 'HHT NO. - NAME NOT MAPPED', 'NOT IN CARD MASTER'))) AS EMP_NAME,
  l.HHT_ID || ' - ' || COALESCE(c.NAME, '?') AS SCANNER,
  COALESCE(c.DESIG, '-') AS DESIG, COALESCE(c.DEPT, '-') AS DEPT, IFF(c.CARD_NO IS NULL, 'N', 'Y') AS NAME_MAPPED,
  l.PO, l.CRATE, l.MATNR, l.QTY,
  l.SCAN_DATE || '|' || l.WERKS || '|' || l.CRATE AS CRATE_KEY, l.SCAN_DATE || '|' || l.WERKS || '|' || l.PO AS PO_KEY,
  l.SCAN_DATE || '|' || l.WERKS || '|' || l.HHT_ID AS ID_DAY_KEY, l.WERKS || '|' || l.HHT_ID AS ID_KEY,
  (SELECT TO_VARCHAR(CONVERT_TIMEZONE('America/Los_Angeles', 'Asia/Kolkata', MAX(LOADED_AT)), 'DD-MM-YYYY HH24:MI') FROM V2RETAIL.GOLD.PUTWAY_SAP_LIVE_LINES) AS LAST_REFRESHED
FROM l LEFT JOIN V2RETAIL.GOLD.WM_MANPOWER_CARD c ON c.CARD_NO = l.HHT_ID"""


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else newest()
    rows, bm, card = read(path)
    if not rows:
        raise SystemExit(f"no employee rows in {path}")
    dates = sorted({r[0] for r in rows})
    cur = connect().cursor()
    cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    ddl = ", ".join(f"{c} {'DATE' if t == 'DATE' else 'FLOAT' if t in ('N', 'HRS') else 'VARCHAR'}" for c, _, t in COLS)
    cur.execute(f"CREATE TABLE IF NOT EXISTS {T} ({ddl}, SOURCE_FILE VARCHAR, LOADED_AT TIMESTAMP_NTZ) "
                f"COMMENT = 'Central DC manpower productivity (employee x day), from the daily manpower Excel. load_manpower_prod.py'")
    now = dt.datetime.now().replace(microsecond=0)
    cur.execute("BEGIN")
    cur.execute(f"DELETE FROM {T} WHERE WORK_DATE IN ({', '.join(['%s'] * len(dates))})", dates)
    cur.executemany(f"INSERT INTO {T} VALUES ({', '.join(['%s'] * (len(COLS) + 2))})",
                    [r + [os.path.basename(path), now] for r in rows])
    cur.execute("COMMIT")
    if bm:
        cur.execute(f"CREATE OR REPLACE TABLE {TB} (DEPT VARCHAR, PROCESS VARCHAR, SUB_PROCESS VARCHAR, BENCHMARK_PER_DAY FLOAT, "
                    f"BENCHMARK_TEXT VARCHAR, REMARK VARCHAR) COPY GRANTS COMMENT = 'DC process wise benchmark (per 8 h day), BECHMARK sheet of the manpower Excel'")
        cur.executemany(f"INSERT INTO {TB} VALUES (%s, %s, %s, %s, %s, %s)", bm)
    if card:
        cur.execute("CREATE OR REPLACE TABLE V2RETAIL.GOLD.WM_MANPOWER_CARD (CARD_NO VARCHAR, NAME VARCHAR, GENDER VARCHAR, DOJ DATE, "
                    "DESIG VARCHAR, DEPT VARCHAR) COPY GRANTS COMMENT = 'Central DC employee card master (CARD NO. sheet of the manpower Excel)'")
        cur.executemany("INSERT INTO V2RETAIL.GOLD.WM_MANPOWER_CARD VALUES (%s, %s, %s, %s, %s, %s)", card)
    cur.execute(VIEW)
    cur.execute(PUT01_VIEW)
    cur.execute("GRANT SELECT ON VIEW V2RETAIL.PULSE.V_WM_PUT01_CRATE_SCAN TO ROLE PULSE_SVC_ROLE")
    cur.execute("GRANT SELECT ON VIEW V2RETAIL.PULSE.V_WM_MANPOWER_PROD TO ROLE PULSE_SVC_ROLE")
    n, d0, d1 = cur.execute(f"SELECT COUNT(*), MIN(WORK_DATE), MAX(WORK_DATE) FROM {T}").fetchone()
    log(f"OK {os.path.basename(path)}: {len(rows)} rows for {dates[0]}..{dates[-1]}; benchmark {len(bm)}; table {n} rows {d0}..{d1}")


if __name__ == "__main__":
    main()
