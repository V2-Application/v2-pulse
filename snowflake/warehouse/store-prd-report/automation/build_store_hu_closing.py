"""STORE PRD-0005 dashboard (user 12-11 "make this report on closing data in snowflake, not live"):
store HUs CREATED / DISPATCHED (PGI + invoice + gate exit) / dispatch IN PROCESS per closing day, HU x article.

Snowflake closing data (D-1, loaded ~05:30-06:40 IST):
  CREATED     BRONZE.VEKP ERDAT = day + BRONZE.VEPO WERKS = store, LGORT <> ''   (same rule as STORE HU - HUB LISTING)
  DISPATCHED  BRONZE.ZGEHD gate exit (PCODE = store, EXDATE = day) -> invoices CHNO..CHNO5 -> delivery
              -> HUs (GOLD.STORE_HU_DISPATCHED VPOBJ 01 / BRONZE.VEKP VPOBJ 01, VPOBJKEY = delivery) -> BRONZE.VEPO lines
  IN PROCESS  BRONZE.LIKP PGI (WADAT_IST) in the last 7 closing days from a store, no gate exit yet;
              LIKP.FKSTK = 'C' -> INVOICE DONE - GATE EXIT PENDING, else PGI DONE - INVOICE PENDING
The only SAP read: invoice -> delivery (VBRP.VGBEL) for exited store invoices, because the 0090xxxxxx STO invoices are not
in Snowflake VBRK/VBRP/VBFA. Cached in GOLD.STORE_INV_DLV_CACHE (each invoice read once).
Writes GOLD.STORE_HU_TD_EVENTS + GOLD.STORE_HU_TD_DETAIL (35 closing days). Daily task after the Snowflake loads.
Usage: python build_store_hu_closing.py [--days=35]
"""
import datetime as dt
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
EVENTS = "V2RETAIL.GOLD.STORE_HU_TD_EVENTS"
DETAIL = "V2RETAIL.GOLD.STORE_HU_TD_DETAIL"
CACHE = "V2RETAIL.GOLD.STORE_INV_DLV_CACHE"
HUCACHE = "V2RETAIL.GOLD.STORE_DLV_HU_CACHE"         # delivery -> HUs (SAP VEKP VPOBJ 01), read once per delivery
LOG = os.path.join(HERE, "store_hu_closing_log.txt")
DAYS = next((int(a.split("=")[1]) for a in sys.argv if a.startswith("--days=")), 35)
PGI_DAYS = 7


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main():
    t0 = dt.datetime.now()
    y = dt.date.today() - dt.timedelta(days=1)                       # latest closing day
    s = y - dt.timedelta(days=DAYS - 1)
    p0 = y - dt.timedelta(days=PGI_DAYS - 1)
    Y, S, P0 = f"{y:%Y%m%d}", f"{s:%Y%m%d}", f"{p0:%Y%m%d}"
    sf = h.SF()
    c = sf.cur
    c.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    c.execute("USE SECONDARY ROLES ALL")
    c.execute("USE WAREHOUSE COMPUTE_WH")
    c.execute("USE SCHEMA V2RETAIL.PUBLIC")
    log(f"run start: closing {s}..{y}, PGI window from {p0}")

    c.execute("""CREATE OR REPLACE TEMPORARY TABLE T_ST AS
                 SELECT DISTINCT ST_CD FROM V2RETAIL.BRONZE.STORE_PLANT_MASTER_DV2 WHERE ST_TYP = 'STORE'""")
    # ---- store gate exits (one row per exit x invoice)
    c.execute(f"""CREATE OR REPLACE TEMPORARY TABLE T_EX AS
        WITH z AS (SELECT * FROM V2RETAIL.BRONZE.ZGEHD WHERE EXDATE BETWEEN '{S}' AND '{Y}'
                     AND PCODE IN (SELECT ST_CD FROM T_ST)
                   QUALIFY ROW_NUMBER() OVER (PARTITION BY DOCNO2 ORDER BY EXTRACT_DATE DESC NULLS LAST) = 1)
        SELECT DISTINCT z.DOCNO1 GATE_PASS, z.DOCNO2 GATE_EXIT_NO, z.PCODE, z.SCODE, z.EXDATE, z.EXTIME, z.LRNO,
               LPAD(TRIM(f.value::STRING), 10, '0') INVOICE
          FROM z, LATERAL FLATTEN(INPUT => ARRAY_CONSTRUCT(z.CHNO, z.CHNO1, z.CHNO2, z.CHNO3, z.CHNO4, z.CHNO5)) f
         WHERE NULLIF(TRIM(f.value::STRING), '') IS NOT NULL""")
    # ---- invoice -> delivery: cache, SAP VBRP only for new invoices
    c.execute(f"CREATE TABLE IF NOT EXISTS {CACHE} (INVOICE VARCHAR, DELIVERY VARCHAR, LOADED_AT TIMESTAMP_NTZ)")
    new = [r[0] for r in sf.q(f"SELECT DISTINCT INVOICE FROM T_EX WHERE INVOICE NOT IN (SELECT INVOICE FROM {CACHE})")]
    rows = h.pull_list("VBRP", ["VBELN", "VGBEL"], "VBELN", new, per=20) if new else []
    pairs = sorted({(r["VBELN"].strip(), r["VGBEL"].strip()) for r in rows if (r.get("VGBEL") or "").strip()})
    got = {p[0] for p in pairs}
    pairs += [(i, "") for i in new if i not in got]                  # invoice not found: cached as blank, not re-read
    if pairs:
        c.executemany(f"INSERT INTO {CACHE} VALUES (%s, %s, CURRENT_TIMESTAMP())", pairs)
    log(f"  gate exits {sf.q('SELECT COUNT(DISTINCT GATE_EXIT_NO), COUNT(DISTINCT INVOICE) FROM T_EX')[0]}, "
        f"new invoices read from SAP {len(new)}")
    # ---- delivery -> HUs: cache, SAP VEKP (VPOBJ 01) only for deliveries not read yet (exited + PGI'd in the window)
    c.execute(f"CREATE TABLE IF NOT EXISTS {HUCACHE} (DELIVERY VARCHAR, VENUM VARCHAR, EXIDV VARCHAR, LOADED_AT TIMESTAMP_NTZ)")
    dl = [r[0] for r in sf.q(f"""
        SELECT DISTINCT DELIVERY FROM (
          SELECT k.DELIVERY FROM T_EX e JOIN {CACHE} k ON k.INVOICE = e.INVOICE AND k.DELIVERY <> ''
          UNION SELECT VBELN FROM V2RETAIL.BRONZE.LIKP WHERE VSTEL IN (SELECT ST_CD FROM T_ST)
                  AND WADAT_IST BETWEEN '{P0}' AND '{Y}')
        WHERE DELIVERY NOT IN (SELECT DELIVERY FROM {HUCACHE})""")]
    hu = h.pull_list("VEKP", ["VENUM", "EXIDV", "VPOBJKEY"], "VPOBJKEY", dl, prefix_toks=("VPOBJ = '01' AND",), per=50) if dl else []
    hp = sorted({(r["VPOBJKEY"].strip(), r["VENUM"].strip(), r["EXIDV"].strip()) for r in hu})
    seen = {x[0] for x in hp}
    hp += [(d, "", "") for d in dl if d not in seen]                 # delivery without HU: cached so it is not re-read
    for i in range(0, len(hp), 10000):
        c.executemany(f"INSERT INTO {HUCACHE} VALUES (%s, %s, %s, CURRENT_TIMESTAMP())", hp[i:i + 10000])
    log(f"  new deliveries read from SAP {len(dl)} -> {len(hu)} HUs")

    c.execute(f"""CREATE OR REPLACE TEMPORARY TABLE T_EVT AS
    WITH lk AS (SELECT VBELN, VSTEL, WERKS, LFART, WADAT_IST, SPE_WAUHR_IST, FKSTK FROM V2RETAIL.BRONZE.LIKP
                 WHERE VSTEL IN (SELECT ST_CD FROM T_ST) AND ERDAT >= TO_CHAR(DATEADD(day, -60, '{s}'::DATE), 'YYYYMMDD')
                QUALIFY ROW_NUMBER() OVER (PARTITION BY VBELN ORDER BY EXTRACT_DATE DESC NULLS LAST) = 1),
    dx AS (SELECT k.DELIVERY, e.*                                   -- delivery -> its (latest) gate exit
             FROM T_EX e JOIN {CACHE} k ON k.INVOICE = e.INVOICE AND k.DELIVERY <> ''
           QUALIFY ROW_NUMBER() OVER (PARTITION BY k.DELIVERY ORDER BY e.EXDATE DESC, e.EXTIME DESC) = 1),
    kp AS (SELECT VENUM, MAX(EXIDV) EXIDV, MAX(ERDAT) ERDAT, MAX(IFF(VPOBJ = '01', VPOBJKEY, NULL)) DLV0
             FROM V2RETAIL.BRONZE.VEKP WHERE ERDAT >= TO_CHAR(DATEADD(day, -120, '{s}'::DATE), 'YYYYMMDD') GROUP BY 1),
    hd AS (SELECT VENUM, DELIVERY, EXIDV FROM {HUCACHE} WHERE VENUM <> ''    -- SAP delivery -> HUs (latest read per HU)
           QUALIFY ROW_NUMBER() OVER (PARTITION BY VENUM ORDER BY LOADED_AT DESC, DELIVERY DESC) = 1),
    hs AS (SELECT hd.VENUM, hd.EXIDV HU_EXIDV, hd.DELIVERY, COALESCE(lk.VSTEL, dx.PCODE) VSTEL,
                  COALESCE(lk.WERKS, dx.SCODE) TO_PLANT, lk.LFART, lk.WADAT_IST, lk.FKSTK,
                  dx.INVOICE, dx.GATE_PASS, dx.GATE_EXIT_NO, dx.EXDATE, dx.EXTIME, dx.LRNO,
                  CASE WHEN dx.DELIVERY IS NOT NULL THEN 'GATE EXIT DONE'
                       WHEN lk.WADAT_IST IS NULL OR lk.WADAT_IST IN ('', '00000000') THEN 'ON DELIVERY - PGI PENDING'
                       WHEN lk.FKSTK = 'C' THEN 'INVOICE DONE - GATE EXIT PENDING' ELSE 'PGI DONE - INVOICE PENDING' END STAGE
             FROM hd LEFT JOIN lk ON lk.VBELN = hd.DELIVERY LEFT JOIN dx ON dx.DELIVERY = hd.DELIVERY
            WHERE lk.VBELN IS NOT NULL OR dx.DELIVERY IS NOT NULL),   -- exited delivery kept even if missing in Snowflake LIKP
    vp AS (SELECT DISTINCT VENUM, VEPOS, LTRIM(MATNR, '0') ARTICLE, TRY_TO_DECIMAL(VEMNG, 18, 3) QTY, WERKS, LGORT
             FROM V2RETAIL.BRONZE.VEPO
            WHERE VENUM IN (SELECT VENUM FROM kp WHERE ERDAT BETWEEN '{S}' AND '{Y}' UNION SELECT VENUM FROM hs))
    -- CREATED at a store on the closing day
    SELECT 'CREATED' EVENT, TO_DATE(kp.ERDAT, 'YYYYMMDD') EVENT_DATE, '' EVENT_TIME, vp.WERKS STORE_CODE, kp.VENUM, kp.EXIDV,
           kp.ERDAT HU_ERDAT, hs.DELIVERY, hs.LFART, hs.TO_PLANT, hs.WADAT_IST, hs.INVOICE, hs.GATE_PASS, hs.GATE_EXIT_NO,
           hs.EXDATE, hs.EXTIME, hs.LRNO, COALESCE(hs.STAGE, 'PACKED AT STORE') STAGE, vp.LGORT, vp.ARTICLE, vp.QTY
      FROM kp JOIN vp ON vp.VENUM = kp.VENUM AND vp.WERKS IN (SELECT ST_CD FROM T_ST) AND COALESCE(vp.LGORT, '') <> ''
      LEFT JOIN hs ON hs.VENUM = kp.VENUM
     WHERE kp.ERDAT BETWEEN '{S}' AND '{Y}'
    UNION ALL   -- DISPATCHED = gate exit of the closing day (PGI + invoice done before it)
    SELECT 'DISPATCHED', TO_DATE(hs.EXDATE, 'YYYYMMDD'), hs.EXTIME, hs.VSTEL, hs.VENUM, COALESCE(kp.EXIDV, hs.HU_EXIDV), kp.ERDAT, hs.DELIVERY,
           hs.LFART, hs.TO_PLANT, hs.WADAT_IST, hs.INVOICE, hs.GATE_PASS, hs.GATE_EXIT_NO, hs.EXDATE, hs.EXTIME, hs.LRNO,
           hs.STAGE, vp.LGORT, vp.ARTICLE, vp.QTY
      FROM hs JOIN vp ON vp.VENUM = hs.VENUM LEFT JOIN kp ON kp.VENUM = hs.VENUM
     WHERE hs.STAGE = 'GATE EXIT DONE'
    UNION ALL   -- IN PROCESS = PGI in the last 7 closing days, no gate exit yet (status as of the latest closing)
    SELECT 'IN PROCESS', TO_DATE(hs.WADAT_IST, 'YYYYMMDD'), '', hs.VSTEL, hs.VENUM, COALESCE(kp.EXIDV, hs.HU_EXIDV), kp.ERDAT, hs.DELIVERY,
           hs.LFART, hs.TO_PLANT, hs.WADAT_IST, NULL, NULL, NULL, NULL, NULL, NULL, hs.STAGE, vp.LGORT, vp.ARTICLE, vp.QTY
      FROM hs JOIN vp ON vp.VENUM = hs.VENUM LEFT JOIN kp ON kp.VENUM = hs.VENUM
     WHERE hs.STAGE IN ('PGI DONE - INVOICE PENDING', 'INVOICE DONE - GATE EXIT PENDING')
       AND hs.WADAT_IST BETWEEN '{P0}' AND '{Y}'""")

    def d8(col):
        return f"TRY_TO_DATE(NULLIF(NULLIF({col}, ''), '00000000'), 'YYYYMMDD')"

    def t6(col):
        return f"IFF(LENGTH({col}) >= 6, SUBSTR({col}, 1, 2) || ':' || SUBSTR({col}, 3, 2) || ':' || SUBSTR({col}, 5, 2), '')"
    c.execute(f"""CREATE OR REPLACE TABLE {EVENTS} AS
        SELECT EVENT, EVENT_DATE, {t6('EVENT_TIME')} EVENT_TIME, STORE_CODE, LTRIM(EXIDV, '0') HU, {d8('HU_ERDAT')} HU_CREATED_DATE,
               '' HU_CREATED_TIME, '' CREATED_BY, DELIVERY, LFART DLV_TYPE, TO_PLANT, {d8('WADAT_IST')} PGI_DATE,
               LTRIM(INVOICE, '0') INVOICE, GATE_PASS, GATE_EXIT_NO, {d8('EXDATE')} EXIT_DATE, {t6('EXTIME')} EXIT_TIME,
               LRNO VEHICLE, STAGE DISPATCH_STAGE, LGORT SLOC, ARTICLE, SUM(QTY)::FLOAT QTY,
               CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ REFRESHED_AT
          FROM T_EVT WHERE EXIDV IS NOT NULL GROUP BY ALL""")
    c.execute(f"""CREATE OR REPLACE TABLE {DETAIL} AS
        WITH s AS (SELECT * FROM V2RETAIL.BRONZE.STORE_PLANT_MASTER_DV2 QUALIFY ROW_NUMBER() OVER (PARTITION BY ST_CD ORDER BY ST_CD) = 1),
        w AS (SELECT WERKS, MAX(NAME1) NAME1 FROM V2RETAIL.BRONZE.T001W GROUP BY 1),
        v AS (SELECT TO_VARCHAR(VAR_ARTICLE) AS ART, * FROM V2RETAIL.SILVER.V_VAR_ARTICLE_MASTER
              QUALIFY ROW_NUMBER() OVER (PARTITION BY VAR_ARTICLE ORDER BY MODIFY_DATE DESC NULLS LAST) = 1)
        SELECT e.EVENT, e.EVENT_DATE, e.EVENT_TIME, e.STORE_CODE, s.ST_NM AS STORE_NAME, s.ZONE, s.REG AS REGION, s.STATE,
               COALESCE(s.ST_STAT, 'UPC') AS STORE_STATUS, e.HU, e.HU_CREATED_DATE, e.HU_CREATED_TIME, e.CREATED_BY,
               e.DISPATCH_STAGE, e.DELIVERY, e.DLV_TYPE, e.TO_PLANT, COALESCE(t.ST_NM, tw.NAME1) AS TO_PLANT_NAME, e.PGI_DATE,
               e.INVOICE, e.GATE_PASS, e.GATE_EXIT_NO, e.EXIT_DATE, e.EXIT_TIME, e.VEHICLE, e.SLOC, e.ARTICLE,
               COALESCE(NULLIF(v.ARTICLE_DESC, ''), a.ARTICLE_DESC) AS ARTICLE_DESC,
               COALESCE(NULLIF(v.SEG, ''), h.SEGMENT) AS SEG, COALESCE(NULLIF(v.DIV, ''), h.DIVISION) AS DIV,
               COALESCE(NULLIF(v.SUB_DIV, ''), h.SUB_DIVISION) AS SUB_DIV, COALESCE(NULLIF(v.MAJ_CAT, ''), h.MAJ_CATEGORY) AS MAJ_CAT,
               COALESCE(NULLIF(v.MC_DESC, ''), a.MATERIAL_GROUP_DESC, h.WGBEZ) AS MC_DESC, TO_VARCHAR(v.GEN_ART_NUMBER) AS GEN_ART,
               TO_VARCHAR(v.COLOR) AS COLOR, TO_VARCHAR(v.SIZE_1) AS SIZE, e.QTY, e.REFRESHED_AT,
               '{y}'::DATE AS CLOSING_DATE
          FROM {EVENTS} e
          LEFT JOIN s ON s.ST_CD = e.STORE_CODE
          LEFT JOIN s t ON t.ST_CD = e.TO_PLANT LEFT JOIN w tw ON tw.WERKS = e.TO_PLANT
          LEFT JOIN v ON v.ART = e.ARTICLE
          LEFT JOIN V2RETAIL.SILVER.DIM_ARTICLE_V2 a ON a.ARTICLE_CODE = e.ARTICLE
          LEFT JOIN V2RETAIL.SILVER.DIM_MERCH_HIERARCHY h ON h.MATKL = COALESCE(NULLIF(v.MC_CODE, ''), a.MATERIAL_GROUP)""")
    for t in (EVENTS, DETAIL, CACHE, HUCACHE):
        c.execute(f"GRANT SELECT ON TABLE {t} TO ROLE PULSE_SVC_ROLE")
    for r in sf.q(f"""SELECT EVENT_DATE, EVENT, DISPATCH_STAGE, COUNT(DISTINCT STORE_CODE), COUNT(DISTINCT HU), SUM(QTY)
                      FROM {EVENTS} WHERE EVENT_DATE >= '{p0}' GROUP BY 1, 2, 3 ORDER BY 1, 2, 3"""):
        log(f"  {r[0]} {r[1]} {r[2]}: {r[3]} stores, {r[4]} HUs, {r[5]:.0f} qty")
    log(f"DONE closing {y} in {(dt.datetime.now() - t0).seconds}s")
    import build_store_hu_deleted   # 16-11-2026: HUs deleted at stores + 0005 -> 0001 transfers (own table)
    build_store_hu_deleted.build(c)
    import build_store_0005_rev_corr   # 19-11-2026: reversed 0005 -> 0001 corrections (flag on the 0005 stock without HU tab)
    build_store_0005_rev_corr.build(c)
    import build_store_dlv_0001_gap   # 10-12-2026: store GRT deliveries issued from 0001 instead of 0005 (Delivery gap tab)
    build_store_dlv_0001_gap.build(c)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"FAILED {e!r}")
        raise
