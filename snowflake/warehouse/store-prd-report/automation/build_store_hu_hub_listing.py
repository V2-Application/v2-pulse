"""STORE HU vs HUB LISTING (V2Pulse, folder STORE PRD-0005): HUs created at stores per day (TD = today) and whether each
HU article is listed (extended, MARC) at the hub the store is tagged to (BRONZE.ZWMHUB01 PLANT -> HUB).

Store-created HU = VEPO.WERKS is a store (BRONZE.STORE_PLANT_MASTER_DV2 ST_TYP STORE) and VEPO.LGORT <> ''.
  * completed days: Snowflake BRONZE.VEKP / VEPO (loaded ~05:30 IST with D-1 complete)
  * today (and any day Snowflake does not have yet): live SAP VEKP (ERDAT, VPOBJ 12) + VEPO for those HUs
Listing: Snowflake BRONZE.MBEW (BWKEY = hub) proves "listed"; every miss is checked live in SAP MARC (WERKS = hub).
Listed pairs are cached in GOLD.STORE_HU_HUB_LIST_CACHE, not-listed pairs are re-checked each run.
Writes V2RETAIL.GOLD.STORE_HU_HUB_LISTING (owner PROGRAMMER_DEV_ROLE). Read-only on SAP.
Usage: python build_store_hu_hub_listing.py [--days=7]
"""
import datetime as dt
import os
import sys
from collections import defaultdict

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = "V2RETAIL.GOLD.STORE_HU_HUB_LISTING"
CACHE = "V2RETAIL.GOLD.STORE_HU_HUB_LIST_CACHE"
LOG = os.path.join(HERE, "store_hu_hub_listing_log.txt")
DAYS = next((int(a.split("=")[1]) for a in sys.argv if a.startswith("--days=")), 7)


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main():
    t0 = dt.datetime.now()
    today = dt.date.today()
    start = today - dt.timedelta(days=DAYS - 1)
    sf = h.SF()
    sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    sf.cur.execute("USE SECONDARY ROLES ALL")
    sf.cur.execute("USE SCHEMA V2RETAIL.PUBLIC")

    # day Snowflake is complete up to: VEKP loads ~05:30 with D-1 complete, so anything after the load date is live SAP
    load_day = sf.q("SELECT MAX(TO_DATE(CONVERT_TIMEZONE('Asia/Kolkata', _LOADED_AT::TIMESTAMP_LTZ))) FROM V2RETAIL.BRONZE.VEKP "
                    f"WHERE ERDAT >= '{start:%Y%m%d}'")[0][0]
    sf_last = (load_day - dt.timedelta(days=1)) if load_day else start - dt.timedelta(days=1)
    sf_last = min(sf_last, today - dt.timedelta(days=1))
    log(f"Snowflake VEKP complete up to {sf_last}; live SAP for {sf_last + dt.timedelta(days=1)} .. {today}")

    sf.cur.execute(f"""CREATE OR REPLACE TEMPORARY TABLE T_SFHU AS
        WITH st AS (SELECT ST_CD FROM V2RETAIL.BRONZE.STORE_PLANT_MASTER_DV2 WHERE ST_TYP = 'STORE' GROUP BY 1),
        k AS (SELECT VENUM, MAX(EXIDV) EXIDV, MAX(ERDAT) ERDAT FROM V2RETAIL.BRONZE.VEKP
              WHERE ERDAT >= '{start:%Y%m%d}' AND ERDAT <= '{sf_last:%Y%m%d}' GROUP BY 1)
        SELECT k.ERDAT, k.EXIDV, p.WERKS, MAX(p.LGORT) LGORT, LTRIM(p.MATNR, '0') ARTICLE,
               SUM(TRY_TO_DECIMAL(p.VEMNG, 18, 3)) QTY, 'SNOWFLAKE' SRC
        FROM k JOIN (SELECT DISTINCT VENUM, VEPOS, WERKS, LGORT, MATNR, VEMNG FROM V2RETAIL.BRONZE.VEPO
                     WHERE VENUM IN (SELECT VENUM FROM k)) p ON p.VENUM = k.VENUM
        JOIN st ON st.ST_CD = p.WERKS
        WHERE COALESCE(p.LGORT, '') <> ''
        GROUP BY 1, 2, 3, 5""")

    # live SAP for the days Snowflake does not have yet (store packing = VPOBJ 12)
    vk = []
    d = sf_last + dt.timedelta(days=1)
    while d <= today:
        vk += h.pull("VEKP", ["VENUM", "EXIDV", "ERDAT"], f"ERDAT = '{d:%Y%m%d}' AND VPOBJ = '12'")
        d += dt.timedelta(days=1)
    vp = h.pull_list("VEPO", ["VENUM", "VEPOS", "MATNR", "VEMNG", "WERKS", "LGORT"], "VENUM",
                     [r["VENUM"] for r in vk]) if vk else []
    sf.load("T_LVEKP", ["VENUM", "EXIDV", "ERDAT"], vk)
    sf.load("T_LVEPO", ["VENUM", "VEPOS", "MATNR", "VEMNG", "WERKS", "LGORT"], vp)
    log(f"live SAP: {len(vk)} VPOBJ-12 HUs, {len(vp)} VEPO lines")
    sf.cur.execute("""INSERT INTO T_SFHU
        WITH st AS (SELECT ST_CD FROM V2RETAIL.BRONZE.STORE_PLANT_MASTER_DV2 WHERE ST_TYP = 'STORE' GROUP BY 1)
        SELECT k.ERDAT, k.EXIDV, p.WERKS, MAX(p.LGORT), LTRIM(p.MATNR, '0'), SUM(TRY_TO_DECIMAL(p.VEMNG, 18, 3)), 'LIVE SAP'
        FROM T_LVEKP k JOIN T_LVEPO p ON p.VENUM = k.VENUM JOIN st ON st.ST_CD = p.WERKS
        WHERE COALESCE(p.LGORT, '') <> '' GROUP BY 1, 2, 3, 5""")

    # tagged hub + listing
    sf.cur.execute("""CREATE OR REPLACE TEMPORARY TABLE T_X AS
        SELECT x.*, m.HUB FROM T_SFHU x
        LEFT JOIN (SELECT PLANT, MAX(HUB) HUB FROM V2RETAIL.BRONZE.ZWMHUB01 GROUP BY 1) m ON m.PLANT = x.WERKS""")
    sf.cur.execute(f"CREATE TABLE IF NOT EXISTS {CACHE} (HUB VARCHAR, ARTICLE VARCHAR, LISTED BOOLEAN, CHECKED_AT TIMESTAMP_NTZ)")
    sf.cur.execute(f"""CREATE OR REPLACE TEMPORARY TABLE T_PAIR AS
        SELECT DISTINCT x.HUB, x.ARTICLE,
               (c.LISTED OR EXISTS (SELECT 1 FROM V2RETAIL.BRONZE.MBEW mb
                                    WHERE mb.BWKEY = x.HUB AND LTRIM(mb.MATNR, '0') = x.ARTICLE)) AS LISTED_KNOWN
        FROM T_X x LEFT JOIN {CACHE} c ON c.HUB = x.HUB AND c.ARTICLE = x.ARTICLE AND c.LISTED
        WHERE x.HUB IS NOT NULL""")
    todo = sf.q("SELECT HUB, ARTICLE FROM T_PAIR WHERE NOT COALESCE(LISTED_KNOWN, FALSE)")
    by_hub = defaultdict(list)
    for hub, art in todo:
        by_hub[hub].append(art.zfill(18))
    found = []
    for hub, arts in by_hub.items():
        found += [{"HUB": hub, "ARTICLE": r["MATNR"].lstrip("0")}
                  for r in h.pull_list("MARC", ["MATNR"], "MATNR", arts, prefix_toks=(f"WERKS = '{hub}'", "AND"), per=150)]
    sf.load("T_MARC", ["HUB", "ARTICLE"], found)
    log(f"listing: {len(todo)} hub-article pairs not proven listed in Snowflake -> live MARC: {len(found)} listed")
    sf.cur.execute(f"""MERGE INTO {CACHE} c USING (
          SELECT DISTINCT HUB, ARTICLE, TRUE LISTED FROM T_PAIR WHERE LISTED_KNOWN
          UNION SELECT DISTINCT HUB, ARTICLE, TRUE FROM T_MARC) s
        ON c.HUB = s.HUB AND c.ARTICLE = s.ARTICLE
        WHEN MATCHED AND NOT c.LISTED THEN UPDATE SET LISTED = TRUE, CHECKED_AT = CURRENT_TIMESTAMP()
        WHEN NOT MATCHED THEN INSERT (HUB, ARTICLE, LISTED, CHECKED_AT) VALUES (s.HUB, s.ARTICLE, TRUE, CURRENT_TIMESTAMP())""")

    sf.cur.execute(f"""CREATE OR REPLACE TABLE {TARGET} AS
        WITH t AS (SELECT ST_CD, MAX(ST_NM) ST_NM FROM V2RETAIL.GOLD.STORE_PLANT_MASTER GROUP BY 1),
        w AS (SELECT WERKS, MAX(NAME1) NAME1 FROM V2RETAIL.BRONZE.T001W GROUP BY 1),
        v AS (SELECT TO_VARCHAR(VAR_ARTICLE) ART, DIV, MAJ_CAT, ARTICLE_DESC FROM V2RETAIL.SILVER.V_VAR_ARTICLE_MASTER
              QUALIFY ROW_NUMBER() OVER (PARTITION BY VAR_ARTICLE ORDER BY MODIFY_DATE DESC NULLS LAST) = 1),
        l AS (SELECT DISTINCT HUB, ARTICLE FROM {CACHE} WHERE LISTED)
        SELECT TRY_TO_DATE(x.ERDAT, 'YYYYMMDD') HU_CREATED_DATE, x.WERKS STORE_CODE,
               COALESCE(t.ST_NM, sw.NAME1) STORE_NAME, COALESCE(x.HUB, 'NO HUB TAGGED') HUB_CODE,
               COALESCE(ht.ST_NM, hw.NAME1) HUB_NAME, LTRIM(x.EXIDV, '0') HU, x.LGORT SLOC, x.ARTICLE,
               v.ARTICLE_DESC, v.DIV, v.MAJ_CAT, x.QTY,
               CASE WHEN x.HUB IS NULL THEN 'NO HUB TAGGED' WHEN l.ARTICLE IS NOT NULL THEN 'LISTED' ELSE 'NOT LISTED' END LISTING_STATUS,
               x.SRC SOURCE,
               CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ REFRESHED_AT
        FROM T_X x
        LEFT JOIN l ON l.HUB = x.HUB AND l.ARTICLE = x.ARTICLE
        LEFT JOIN t ON t.ST_CD = x.WERKS LEFT JOIN w sw ON sw.WERKS = x.WERKS
        LEFT JOIN t ht ON ht.ST_CD = x.HUB LEFT JOIN w hw ON hw.WERKS = x.HUB
        LEFT JOIN v ON v.ART = x.ARTICLE""")
    sf.cur.execute(f"GRANT SELECT ON TABLE {TARGET} TO ROLE DATA_PLATFORM_ADMIN")
    for r in sf.q(f"""SELECT HU_CREATED_DATE, COUNT(DISTINCT HU), COUNT(*), SUM(IFF(LISTING_STATUS = 'LISTED', 1, 0)),
                      SUM(IFF(LISTING_STATUS = 'NOT LISTED', 1, 0)) FROM {TARGET} GROUP BY 1 ORDER BY 1"""):
        log(f"  {r[0]}: {r[1]} HUs, {r[2]} HU-art lines, listed {r[3]}, not listed {r[4]}")
    log(f"DONE {TARGET} in {(dt.datetime.now() - t0).seconds}s")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"FAILED {e!r}")
        raise
