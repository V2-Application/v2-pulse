"""RDC HU CREATION - DUPLICATE HU tab (user 26-11-2026).
Duplicate HU = one EXTERNAL HU (VEKP.EXIDV2, the crate / carton label scanned at packing) carrying 2+ INTERNAL HUs
(VEKP.VENUM / EXIDV) where a HU was created at RDC DH24 / DW01 / DK04.

Snowflake BRONZE.VEKP has no EXIDV2, so this pulls live SAP VEKP (HUs with an external HU, per created-on day):
  * GOLD.RDC_HU_EXT_MAP   VENUM -> EXIDV2 map. Normal run re-pulls the last DAYS days (deleted HUs drop out);
                          `--backfill` pulls from FROM_DT.
  * GOLD.RDC_HU_DUP       one row per internal HU of a duplicate external HU, with REASON (rebuilt every run).
Creation delivery = first-loaded BRONZE.VEKP.VPOBJKEY (live SAP re-points a HU to the hub->store delivery when the
hub re-assigns it), RDC = that delivery's LIKP.VSTEL, STO = LIPS.VGBEL, content = BRONZE.VEPO article x qty.
Seen 12..26-11-2026: 138 duplicate labels, all DH24, all = crate-close posted twice (2 STO + 2 deliveries + 2 HUs
seconds apart, same articles/qty), one PGI done, the other open at DH24.
"""
import csv
import json
import datetime as dt
import os
import sys
import tempfile
import time
import traceback
import urllib.error

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
from build_bin_art_report import connect  # noqa: E402
from build_bulk_bin_report import sap_call as _sap_call  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "run_log.txt")
ROLE = "PROGRAMMER_DEV_ROLE"
MAP = "V2RETAIL.GOLD.RDC_HU_EXT_MAP"
DUP = "V2RETAIL.GOLD.RDC_HU_DUP"
FROM_DT = dt.date(2025, 4, 1)
DAYS = 7
FIELDS = ["VENUM", "EXIDV", "EXIDV2", "ERDAT", "ERNAM", "STATUS", "VPOBJ", "VPOBJKEY", "VSTEL", "VHILM", "HANDLE"]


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
            log(f"  SAP retry {n + 1}: {e}")
            time.sleep(5 * (n + 1))


def pull(days):
    rows = []
    for d in days:
        ds = d.strftime("%Y%m%d")
        res = sap_call("sap_read_table", {"env": "prod", "table": "VEKP", "fields": FIELDS,
                                          "where": f"ERDAT = '{ds}' AND EXIDV2 <> ''", "limit": 500000})
        if "rows" not in res:
            raise RuntimeError(f"{ds}: {res}")
        got = res["rows"]
        if res.get("row_count", len(got)) != len(got):
            raise RuntimeError(f"{ds}: row_count {res.get('row_count')} != rows {len(got)}")
        rows += [tuple((r.get(f) or "").strip() for f in FIELDS) for r in got]
        if d.day == 1 or len(days) < 40:
            log(f"  {ds}: {len(got)} HUs with external HU (total {len(rows)})")
    return rows


def load_map(cur, days):
    rows = pull(days)
    fn = os.path.join(tempfile.gettempdir(), "rdc_hu_ext_map.csv")
    with open(fn, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)
    cols = ", ".join(f"{c} VARCHAR" for c in FIELDS)
    cur.execute(f"CREATE TABLE IF NOT EXISTS {MAP} ({cols}, LOADED_AT TIMESTAMP_NTZ)")
    cur.execute(f"ALTER TABLE {MAP} ADD COLUMN IF NOT EXISTS DELETED_AT TIMESTAMP_NTZ")
    cur.execute(f"CREATE OR REPLACE TEMPORARY TABLE RDC_HU_EXT_STAGE ({cols})")
    cur.execute(f"PUT 'file://{fn.replace(os.sep, '/')}' @%RDC_HU_EXT_STAGE OVERWRITE=TRUE")
    cur.execute("COPY INTO RDC_HU_EXT_STAGE FROM @%RDC_HU_EXT_STAGE "
                "FILE_FORMAT=(TYPE=CSV FIELD_OPTIONALLY_ENCLOSED_BY='\"') PURGE=TRUE")
    cur.execute("SELECT COUNT(*) FROM RDC_HU_EXT_STAGE")
    n = cur.fetchone()[0]
    if n != len(rows):
        raise RuntimeError(f"COPY loaded {n}/{len(rows)}")
    lo, hi = min(days).strftime("%Y%m%d"), max(days).strftime("%Y%m%d")
    cur.execute("BEGIN")
    # 30-11: do NOT drop HUs missing from the new pull - a deleted duplicate HU = correction done; check_live() flags it
    cur.execute(f"DELETE FROM {MAP} WHERE ERDAT BETWEEN '{lo}' AND '{hi}' AND VENUM IN (SELECT VENUM FROM RDC_HU_EXT_STAGE)")
    cur.execute(f"INSERT INTO {MAP} SELECT {', '.join(FIELDS)}, CURRENT_TIMESTAMP(), NULL FROM RDC_HU_EXT_STAGE")
    cur.execute("COMMIT")
    log(f"map: {len(rows)} HUs for {lo}..{hi}")


LIVE = {"LIKP": ["VBELN", "VSTEL", "KUNNR", "ERDAT", "ERZET", "WADAT_IST"],
        "LIPS": ["VBELN", "POSNR", "VGBEL"],
        "VEPO": ["VENUM", "VEPOS", "MATNR", "VEMNG"]}


def stage(cur, name, cols, rows):
    fn = os.path.join(tempfile.gettempdir(), f"{name}.csv")
    with open(fn, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)
    cur.execute(f"CREATE OR REPLACE TABLE V2RETAIL.GOLD.{name} ({', '.join(c + ' VARCHAR' for c in cols)})")
    cur.execute(f"PUT 'file://{fn.replace(os.sep, '/')}' @%{name} OVERWRITE=TRUE")
    cur.execute(f"COPY INTO V2RETAIL.GOLD.{name} FROM @%{name} FILE_FORMAT=(TYPE=CSV FIELD_OPTIONALLY_ENCLOSED_BY='\"') PURGE=TRUE")


def load_live(cur, since):
    """Snowflake LIKP / LIPS / VEPO lag ~1 day: pull them live from SAP for duplicate HUs created since `since`
    (incl. today). Older duplicates use Snowflake BRONZE."""
    cur.execute(f"""SELECT DISTINCT m.VENUM, m.VPOBJKEY FROM {MAP} m
        JOIN (SELECT EXIDV2 FROM {MAP} GROUP BY 1 HAVING COUNT(DISTINCT VENUM) > 1) d ON d.EXIDV2 = m.EXIDV2
        WHERE m.ERDAT >= '{since:%Y%m%d}'""")
    hus = cur.fetchall()
    venums = sorted({h[0] for h in hus})
    dlvs = sorted({h[1] for h in hus if h[1].isdigit()})
    cur.execute(f"SELECT DISTINCT VPOBJKEY FROM V2RETAIL.BRONZE.VEKP WHERE VENUM IN (SELECT VALUE FROM TABLE(FLATTEN(PARSE_JSON(%s))))",
                (str(venums).replace("'", '"'),))
    dlvs = sorted(set(dlvs) | {r[0] for r in cur.fetchall() if r[0] and r[0].isdigit()})
    out = {}
    for tab, key, keys in (("LIKP", "VBELN", dlvs), ("LIPS", "VBELN", dlvs), ("VEPO", "VENUM", venums)):
        rows = []
        for i in range(0, len(keys), 5):
            w = " OR ".join(f"{key} = '{k}'" for k in keys[i:i + 5])
            res = sap_call("sap_read_table", {"env": "prod", "table": tab, "fields": LIVE[tab], "where": w, "limit": 100000})
            if "rows" not in res:
                raise RuntimeError(f"{tab}: {res}")
            rows += [tuple((r.get(f) or "").strip() for f in LIVE[tab]) for r in res["rows"]]
        # 30-11: cumulative cache - rows of HUs / deliveries deleted later (= corrected) are kept, re-read keys replaced
        new, main = f"RDC_HU_DUP_LIVE_{tab}_NEW", f"V2RETAIL.GOLD.RDC_HU_DUP_LIVE_{tab}"
        stage(cur, new, LIVE[tab], rows)
        cur.execute(f"CREATE TABLE IF NOT EXISTS {main} LIKE V2RETAIL.GOLD.{new}")
        cur.execute(f"DELETE FROM {main} WHERE {key} IN (SELECT {key} FROM V2RETAIL.GOLD.{new})")
        cur.execute(f"INSERT INTO {main} SELECT * FROM V2RETAIL.GOLD.{new}")
        out[tab] = len(rows)
    log(f"live SAP for {len(venums)} recent duplicate HUs / {len(dlvs)} deliveries: {out}")


VEVW = "V2RETAIL.GOLD.RDC_HU_DUP_VEVW"
VEVW_FROM = "20261001"   # history only for duplicates touching Oct-2026 onwards (tab shows November)


def load_vevw(cur, since):
    """SAP VEVW = HU where-used history by VEKP.HANDLE: OBJECT 01 = delivery (first one = creation delivery; later ones
    = hub re-assignment), WA = goods issue (PGI), WE = goods receipt at receiver. Cached; recent HUs re-read."""
    cur.execute(f"CREATE TABLE IF NOT EXISTS {VEVW} (HANDLE VARCHAR, OBJECT VARCHAR, OBJKEY VARCHAR, TSTAMP VARCHAR)")
    cur.execute(f"""SELECT DISTINCT m.HANDLE FROM {MAP} m
        JOIN (SELECT EXIDV2 FROM {MAP} GROUP BY 1 HAVING COUNT(DISTINCT VENUM) > 1) d ON d.EXIDV2 = m.EXIDV2
        WHERE m.HANDLE <> '' AND m.DELETED_AT IS NULL AND (m.ERDAT >= '{since:%Y%m%d}' OR m.HANDLE NOT IN (SELECT HANDLE FROM {VEVW}))
          AND m.EXIDV2 IN (SELECT EXIDV2 FROM {MAP} WHERE ERDAT >= '{VEVW_FROM}')""")
    hs = sorted(r[0] for r in cur.fetchall())
    rows, bad = [], []
    vf = ["HANDLE", "OBJECT", "OBJKEY", "TSTAMP"]

    def read(group):
        w = " OR ".join(f"HANDLE = '{h}'" for h in group)
        return sap_call("sap_read_table", {"env": "prod", "table": "VEVW", "fields": vf, "where": w, "limit": 10000})
    for i in range(0, len(hs), 5):
        res = read(hs[i:i + 5])
        if "rows" not in res:      # a HANDLE with ' or other odd chars breaks the RFC WHERE parser: go one by one
            got = []
            for h in hs[i:i + 5]:
                r1 = read([h]) if "'" not in h else {}
                if "rows" in r1:
                    got += r1["rows"]
                else:
                    bad.append(h)
            res = {"rows": got}
        rows += [tuple((r.get(f) or "").strip() for f in vf) for r in res["rows"]]
    if bad:
        log(f"VEVW: {len(bad)} handles unreadable via RFC (fall back to Snowflake / live delivery): {bad[:5]}")
    stage(cur, "RDC_HU_DUP_VEVW_STAGE", ["HANDLE", "OBJECT", "OBJKEY", "TSTAMP"], rows)
    cur.execute("BEGIN")
    cur.execute(f"DELETE FROM {VEVW} WHERE HANDLE IN (SELECT VALUE::VARCHAR FROM TABLE(FLATTEN(PARSE_JSON(%s))))",
                (json.dumps(hs),))
    cur.execute(f"INSERT INTO {VEVW} SELECT * FROM V2RETAIL.GOLD.RDC_HU_DUP_VEVW_STAGE")
    cur.execute("COMMIT")
    log(f"VEVW: {len(hs)} HU handles re-read, {len(rows)} history rows")


def chunks(lst, n):
    for i in range(0, len(lst), n):
        yield lst[i:i + n]


def check_live(cur):
    """30-11: correction tracking. Every internal HU of a duplicate group touching VEVW_FROM onwards is re-read from live
    VEKP: gone (or external label removed) -> DELETED_AT set (= corrected); back / still there -> DELETED_AT cleared."""
    cur.execute(f"""SELECT DISTINCT m.VENUM, m.EXIDV2 FROM {MAP} m
        JOIN (SELECT EXIDV2 FROM {MAP} GROUP BY 1 HAVING COUNT(DISTINCT VENUM) > 1) d ON d.EXIDV2 = m.EXIDV2
        WHERE m.EXIDV2 IN (SELECT EXIDV2 FROM {MAP} WHERE ERDAT >= '{VEVW_FROM}')""")
    hus = dict(cur.fetchall())
    live = {}
    for c in chunks(sorted(hus), 40):
        res = sap_call("sap_read_table", {"env": "prod", "table": "VEKP", "fields": ["VENUM", "EXIDV2"],
                                          "where": "VENUM IN (" + ",".join(f"'{v}'" for v in c) + ")", "limit": 1000})
        if "rows" not in res:
            raise RuntimeError(f"VEKP check: {res}")
        live.update({r["VENUM"].strip(): (r.get("EXIDV2") or "").strip() for r in res["rows"]})
    gone = [v for v, e in hus.items() if live.get(v) != e]
    here = [v for v in hus if v not in gone]
    cur.execute(f"UPDATE {MAP} SET DELETED_AT = COALESCE(DELETED_AT, CURRENT_TIMESTAMP()) "
                "WHERE VENUM IN (SELECT VALUE::VARCHAR FROM TABLE(FLATTEN(PARSE_JSON(%s))))", (json.dumps(gone),))
    cur.execute(f"UPDATE {MAP} SET DELETED_AT = NULL "
                "WHERE DELETED_AT IS NOT NULL AND VENUM IN (SELECT VALUE::VARCHAR FROM TABLE(FLATTEN(PARSE_JSON(%s))))",
                (json.dumps(here),))
    log(f"check: {len(hus)} duplicate HUs re-read in SAP, {len(gone)} deleted / label removed")


def load_sto(cur):
    """STO of each deleted (corrected) HU: still open in EKPO (no deletion flag, not delivery-complete) -> qty can be
    picked again, the team must close it in ME22N."""
    cur.execute(f"SELECT DISTINCT STO FROM {DUP}_BASE WHERE HU_DELETED_AT IS NOT NULL AND STO IS NOT NULL")
    stos = sorted(r[0] for r in cur.fetchall())
    rows = []
    for c in chunks(stos, 40):
        res = sap_call("sap_read_table", {"env": "prod", "table": "EKPO", "fields": ["EBELN", "EBELP", "LOEKZ", "ELIKZ"],
                                          "where": "EBELN IN (" + ",".join(f"'{v}'" for v in c) + ")", "limit": 50000})
        if "rows" not in res:
            raise RuntimeError(f"EKPO: {res}")
        rows += [tuple((r.get(f) or "").strip() for f in ("EBELN", "EBELP", "LOEKZ", "ELIKZ")) for r in res["rows"]]
    stage(cur, "RDC_HU_DUP_LIVE_EKPO", ["EBELN", "EBELP", "LOEKZ", "ELIKZ"], rows)
    log(f"STO check: {len(stos)} STOs of deleted HUs, {len(rows)} items")


CORR_SQL = f"""
CREATE OR REPLACE TABLE {DUP} AS
WITH e AS (SELECT EBELN, COUNT_IF(COALESCE(LOEKZ, '') = '' AND COALESCE(ELIKZ, '') = '') AS OPEN_ITEMS
           FROM V2RETAIL.GOLD.RDC_HU_DUP_LIVE_EKPO GROUP BY 1),
b AS (SELECT b.*, IFF(b.HU_DELETED_AT IS NOT NULL, e.OPEN_ITEMS, NULL) AS STO_OPEN_ITEMS
      FROM {DUP}_BASE b LEFT JOIN e ON e.EBELN = b.STO),
c AS (SELECT b.*, COUNT_IF(HU_DELETED_AT IS NULL) OVER (PARTITION BY EXIDV2) AS N_LIVE,
             COUNT_IF(HU_DELETED_AT IS NOT NULL) OVER (PARTITION BY EXIDV2) AS N_DEL,
             COUNT_IF(STO_OPEN_ITEMS > 0) OVER (PARTITION BY EXIDV2) AS N_DEL_STO_OPEN
      FROM b)
SELECT c.* REPLACE (IFF(HU_DELETED_AT IS NOT NULL, 'DELETED (corrected)', HU_PGI) AS HU_PGI),
  CASE WHEN REASON_TYPE LIKE '5.%' AND N_DEL = 0 THEN '0. NO CORRECTION NEEDED - hub re-pack'
       WHEN N_LIVE > 1 THEN '1. CORRECTION PENDING - ' || N_LIVE || ' internal HUs still on the label in SAP'
       WHEN N_DEL_STO_OPEN > 0 THEN '2. CORRECTION DONE - extra HU deleted, STO still open (close in ME22N)'
       ELSE '3. CORRECTION DONE - extra HU deleted, STO closed' END AS CORR_STATUS,
  CASE WHEN HU_DELETED_AT IS NULL THEN NULL WHEN STO_OPEN_ITEMS > 0 THEN 'STO OPEN - close in ME22N'
       WHEN STO IS NULL THEN '' ELSE 'STO CLOSED / DELETED' END AS STO_STATUS
FROM c
"""


DUP_SQL = f"""
CREATE OR REPLACE TABLE {DUP}_BASE AS
WITH d AS (SELECT EXIDV2 FROM {MAP} GROUP BY 1 HAVING COUNT(DISTINCT VENUM) > 1),
m AS (SELECT m.* FROM {MAP} m JOIN d ON d.EXIDV2 = m.EXIDV2),
b AS (SELECT VENUM, VPOBJ, VPOBJKEY FROM V2RETAIL.BRONZE.VEKP WHERE VENUM IN (SELECT VENUM FROM m)
      QUALIFY ROW_NUMBER() OVER (PARTITION BY VENUM ORDER BY _LOADED_AT) = 1),
v AS (SELECT HANDLE, MAX(IFF(OBJECT = '01' AND RN = 1, OBJKEY, NULL)) AS DLV0,
             COUNT_IF(OBJECT = '01') AS N_DLV_HIST, COUNT_IF(OBJECT = 'WA') AS N_WA, COUNT_IF(OBJECT = 'WE') AS N_WE
      FROM (SELECT HANDLE, OBJECT, OBJKEY,
                   ROW_NUMBER() OVER (PARTITION BY HANDLE, OBJECT ORDER BY TSTAMP) AS RN FROM {VEVW}) GROUP BY 1),
h AS (SELECT m.EXIDV2, m.VENUM, m.EXIDV, TRY_TO_DATE(m.ERDAT, 'YYYYMMDD') AS HU_DT, m.ERNAM, m.STATUS,
             LTRIM(m.VHILM, '0') AS PM_CD, IFF(v.DLV0 IS NOT NULL, '01', COALESCE(b.VPOBJ, m.VPOBJ)) AS VPOBJ,
             COALESCE(v.DLV0, b.VPOBJKEY, m.VPOBJKEY) AS DLV, m.VPOBJKEY AS DLV_NOW, m.VSTEL AS VSTEL_NOW,
             m.DELETED_AT AS HU_DELETED_AT, COALESCE(v.N_DLV_HIST, 0) AS N_DLV_HIST, COALESCE(v.N_WA, 0) AS N_WA, COALESCE(v.N_WE, 0) AS N_WE
      FROM m LEFT JOIN b ON b.VENUM = m.VENUM LEFT JOIN v ON v.HANDLE = m.HANDLE),
-- BRONZE.LIKP mixes formats: '20260909' / '192008' and (old full load) '2025-07-18T00:00:00' / 'PT20H46M17S'
l AS (SELECT VBELN, VSTEL, KUNNR,
             COALESCE(TRY_TO_DATE(ERDAT, 'YYYYMMDD'), TRY_TO_DATE(LEFT(ERDAT, 10), 'YYYY-MM-DD')) AS ERDAT,
             IFF(ERZET LIKE 'PT%',
                 LPAD(COALESCE(REGEXP_SUBSTR(ERZET, '([0-9]+)H', 1, 1, 'e'), '0'), 2, '0') ||
                 LPAD(COALESCE(REGEXP_SUBSTR(ERZET, '([0-9]+)M', 1, 1, 'e'), '0'), 2, '0') ||
                 LPAD(COALESCE(REGEXP_SUBSTR(ERZET, '([0-9]+)S', 1, 1, 'e'), '0'), 2, '0'),
                 LPAD(REPLACE(ERZET, ':', ''), 6, '0')) AS ERZET,
             COALESCE(TRY_TO_DATE(NULLIF(WADAT_IST, '00000000'), 'YYYYMMDD'), TRY_TO_DATE(LEFT(WADAT_IST, 10), 'YYYY-MM-DD')) AS PGI_D
      FROM (
        SELECT VBELN, VSTEL, KUNNR, ERDAT, ERZET, WADAT_IST, 0 PRI FROM V2RETAIL.GOLD.RDC_HU_DUP_LIVE_LIKP
        UNION ALL
        SELECT VBELN, VSTEL, KUNNR, ERDAT, ERZET, WADAT_IST, 1 FROM V2RETAIL.BRONZE.LIKP
        WHERE VBELN IN (SELECT DLV FROM h UNION SELECT DLV_NOW FROM h))
      QUALIFY ROW_NUMBER() OVER (PARTITION BY VBELN ORDER BY PRI) = 1),
s AS (SELECT VBELN, MAX(NULLIF(VGBEL, '')) STO FROM (
        SELECT VBELN, VGBEL FROM V2RETAIL.GOLD.RDC_HU_DUP_LIVE_LIPS
        UNION ALL SELECT VBELN, VGBEL FROM V2RETAIL.BRONZE.LIPS WHERE VBELN IN (SELECT DLV FROM h)) GROUP BY 1),
p AS (SELECT VENUM, SUM(VEMNG) QTY, COUNT(DISTINCT MATNR) ARTS,
             MD5(LISTAGG(LTRIM(MATNR, '0') || ':' || VEMNG::NUMBER(18,3), ',') WITHIN GROUP (ORDER BY MATNR, VEMNG)) SIG
      FROM (SELECT VENUM, MATNR, SUM(VEMNG) VEMNG FROM (
              SELECT VENUM, MATNR, TRY_TO_NUMBER(VEMNG, 18, 3) VEMNG FROM V2RETAIL.GOLD.RDC_HU_DUP_LIVE_VEPO
              UNION ALL
              SELECT VENUM, MATNR, VEMNG FROM V2RETAIL.BRONZE.VEPO WHERE VENUM IN (SELECT VENUM FROM m)
                AND VENUM NOT IN (SELECT VENUM FROM V2RETAIL.GOLD.RDC_HU_DUP_LIVE_VEPO)
              UNION ALL   -- 30-11: deleted HU with no packed content left anywhere -> its delivery items
              SELECT h.VENUM, i.MATNR, TRY_TO_NUMBER(i.LFIMG::VARCHAR, 18, 3) FROM h
              JOIN V2RETAIL.BRONZE.LIPS i ON i.VBELN = h.DLV AND i.POSNR < '900000'
              WHERE h.HU_DELETED_AT IS NOT NULL
                AND h.VENUM NOT IN (SELECT VENUM FROM V2RETAIL.GOLD.RDC_HU_DUP_LIVE_VEPO)
                AND h.VENUM NOT IN (SELECT VENUM FROM V2RETAIL.BRONZE.VEPO WHERE VENUM IN (SELECT VENUM FROM m)))
            GROUP BY 1, 2) GROUP BY 1),
x AS (SELECT h.*, IFF(h.VPOBJ = '01', l.VSTEL, h.VSTEL_NOW) AS RDC, IFF(h.VPOBJ = '01', l.KUNNR, NULL) AS TO_PLANT,
             s.STO, TRY_TO_TIMESTAMP(TO_CHAR(l.ERDAT, 'YYYYMMDD') || l.ERZET, 'YYYYMMDDHH24MISS') AS DLV_TS,
             IFF(h.N_WA > 0 AND l.PGI_D IS NULL, h.HU_DT, l.PGI_D) AS PGI_DT, ln.VSTEL AS NOW_FROM, ln.KUNNR AS NOW_TO,
             p.QTY, p.ARTS, p.SIG
      FROM h LEFT JOIN l ON l.VBELN = h.DLV LEFT JOIN l ln ON ln.VBELN = h.DLV_NOW AND h.DLV_NOW <> h.DLV
      LEFT JOIN s ON s.VBELN = h.DLV LEFT JOIN p ON p.VENUM = h.VENUM),
g AS (SELECT x.*, COUNT(*) OVER (PARTITION BY EXIDV2) AS INT_HU_CNT,
             ROW_NUMBER() OVER (PARTITION BY EXIDV2 ORDER BY DLV_TS, VENUM) AS HU_SEQ,
             COUNT(DISTINCT SIG) OVER (PARTITION BY EXIDV2) AS N_SIG,
             COUNT(DISTINCT RDC || '>' || COALESCE(TO_PLANT, '')) OVER (PARTITION BY EXIDV2) AS N_ROUTE,
             COUNT(DISTINCT STO) OVER (PARTITION BY EXIDV2) AS N_STO,
             COUNT(DISTINCT DLV) OVER (PARTITION BY EXIDV2) AS N_DLV,
             COUNT(PGI_DT) OVER (PARTITION BY EXIDV2) AS N_PGI,
             DATEDIFF('second', MIN(DLV_TS) OVER (PARTITION BY EXIDV2), MAX(DLV_TS) OVER (PARTITION BY EXIDV2)) AS GAP_SEC,
             MIN(HU_DT) OVER (PARTITION BY EXIDV2) AS FIRST_DT, MAX(HU_DT) OVER (PARTITION BY EXIDV2) AS LAST_DT,
             BOOLOR_AGG(RDC IN ('DH24', 'DW01', 'DK04')) OVER (PARTITION BY EXIDV2) AS RDC_DUP,
             MAX(IFF(RDC IN ('DH24', 'DW01', 'DK04'), RDC, NULL)) OVER (PARTITION BY EXIDV2) AS GRP_RDC,
             COUNT_IF(COALESCE(RDC, '') NOT IN ('DH24', 'DW01', 'DK04')) OVER (PARTITION BY EXIDV2) AS N_HUB,
             LISTAGG(DISTINCT IFF(COALESCE(RDC, '') NOT IN ('DH24', 'DW01', 'DK04'), RDC, NULL), '/')
               OVER (PARTITION BY EXIDV2) AS HUBS,
             COUNT_IF(SIG IS NULL) OVER (PARTITION BY EXIDV2) AS N_EMPTY
      FROM x),
r AS (SELECT g.*,
  CASE WHEN GAP_SEC IS NULL THEN '' WHEN GAP_SEC < 120 THEN GAP_SEC || ' sec'
       WHEN GAP_SEC < 7200 THEN ROUND(GAP_SEC / 60) || ' min' WHEN GAP_SEC < 172800 THEN ROUND(GAP_SEC / 3600) || ' hrs'
       ELSE ROUND(GAP_SEC / 86400) || ' days' END AS GAP_TXT
  FROM g)
SELECT r.*,
  CASE
    WHEN N_DLV = 1 THEN '1. SAME DELIVERY - external HU scanned twice in one delivery'
    WHEN N_HUB > 0 THEN '5. HUB RE-PACK - hub created a new HU with the same external label'
    WHEN N_EMPTY > 0 THEN '4. EMPTY HU - 2nd internal HU created on the label but nothing packed'
    WHEN N_SIG = 1 AND N_ROUTE = 1 AND GAP_SEC <= 600 THEN '2. DOUBLE POSTING - crate close posted twice (2 STO + 2 delivery)'
    WHEN N_SIG = 1 THEN '3. SAME CRATE RE-SENT - same articles/qty packed again on a new STO later'
    ELSE '6. LABEL RE-USED - same external label used for different content'
  END AS REASON_TYPE,
  CASE
    WHEN N_DLV = 1 THEN 'Delivery ' || DLV || ' has ' || INT_HU_CNT || ' internal HUs with the same external HU'
    WHEN N_HUB > 0 THEN 'RDC HU re-packed at hub ' || COALESCE(HUBS, '?') || ' under the same external label, ' || GAP_TXT || ' later'
    WHEN N_EMPTY > 0 THEN N_EMPTY || ' internal HU(s) with no articles, created ' || GAP_TXT || ' after the first'
    WHEN N_SIG = 1 AND N_ROUTE = 1 AND GAP_SEC <= 600 THEN
      N_STO || ' STO + ' || N_DLV || ' deliveries created ' || GAP_TXT || ' apart for the same crate, same route, same articles/qty'
    WHEN N_SIG = 1 THEN 'Same articles/qty under the same label on ' || N_STO || ' STOs, ' || GAP_TXT || ' apart'
      || IFF(N_ROUTE > 1, ' (different to-plant)', ' (same route)')
    ELSE 'Different articles/qty under the same external label, ' || GAP_TXT || ' apart'
  END AS REASON_DETAIL,
  CASE WHEN N_PGI = 0 THEN 'NO PGI - all deliveries open'
       WHEN N_PGI = INT_HU_CNT THEN 'ALL PGI DONE - stock dispatched ' || N_PGI || ' times (check physical / GRC at receiver)'
       ELSE N_PGI || ' PGI done, ' || (INT_HU_CNT - N_PGI) || ' open - open HU still at ' || GRP_RDC || ' (ghost HU)'
  END AS PGI_STATUS,
  CASE WHEN N_WE > 0 THEN 'GR DONE AT RECEIVER' WHEN PGI_DT IS NOT NULL THEN 'PGI DONE (in transit)' ELSE 'OPEN (no PGI)' END AS HU_PGI, TO_CHAR(PGI_DT, 'DD-MM-YYYY') AS PGI_DATE,
  CURRENT_TIMESTAMP() AS REFRESHED_AT
FROM r WHERE RDC_DUP
"""


def main():
    t0 = time.time()
    cur = connect().cursor()
    cur.execute(f"USE ROLE {ROLE}")
    cur.execute("USE WAREHOUSE V2_WH")
    cur.execute("USE SCHEMA V2RETAIL.GOLD")
    today = dt.date.today()
    start = FROM_DT if "--backfill" in sys.argv else today - dt.timedelta(days=DAYS)
    days = [start + dt.timedelta(days=i) for i in range((today - start).days + 1)]
    if "--rebuild" not in sys.argv:
        load_map(cur, days)
    check_live(cur)
    load_live(cur, today - dt.timedelta(days=DAYS))
    load_vevw(cur, today - dt.timedelta(days=DAYS))
    cur.execute(DUP_SQL)
    load_sto(cur)
    cur.execute(CORR_SQL)
    for t in (MAP, DUP):
        for r in ("PULSE_SVC_ROLE", "DATA_PLATFORM_ADMIN"):
            cur.execute(f"GRANT SELECT ON TABLE {t} TO ROLE {r}")
    cur.execute(f"""SELECT COUNT(DISTINCT EXIDV2), COUNT(*), MIN(HU_DT), MAX(HU_DT) FROM {DUP}""")
    log(f"dup ext HU / int HU rows / min / max: {cur.fetchone()}")
    cur.execute(f"SELECT GRP_RDC, LEFT(REASON_TYPE, 20), CORR_STATUS, COUNT(DISTINCT EXIDV2) FROM {DUP} "
                f"WHERE LAST_DT >= '2026-11-01' GROUP BY 1, 2, 3 ORDER BY 4 DESC")
    for r in cur.fetchall():
        log(f"  {r}")
    log(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("FAILED\n" + traceback.format_exc())
        raise
