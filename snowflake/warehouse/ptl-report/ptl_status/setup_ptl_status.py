r"""DO vs Scanning - picking dashboard - PTL (user 30-11-2026).

Snowflake only (user: "make it from Snowflake, not live"). Source = BRONZE.ZWM_WAVE_ZONE_OD, the daily full reload of
SAP ZWM_WAVE_ZONE (open waves, current pick state, ~05:50 IST). It has no dates -> wave date from BRONZE.ZWM_WAVE_ZONE
ERDAT (creation-day extract), fallback LTAK.BDATU of the wave's first TO.
PTL type: ZWM_WAVE_ZONE ETYPE PTL -> PTL-FRESH, GRT -> PTL-GRT. PTL-BIN TO BIN = SAP ZGRT_BINPICK (user 30-11:
"for bin to bin use table zgrt_binpick"): BRONZE.ZGRT_BINPICK_OD (daily full copy, status) + BRONZE.ZGRT_BINPICK
(CREATED_ON = picklist date) + GOLD.ZGRT_BINPICK_SAP (recent picklists re-read from SAP by
load_binpick_sap.py, wins over the nightly copy), cancelled lines (CAN_BY / CAL_TANUM) excluded, qty = QTY_AVAIL, DONE = picked with
P_TANUM, wave = picklist no, no zone.
BIN TO BIN qty (user 30-11): DONE = picked ZGRT_BINPICK lines (source storage type / bin);
PENDING (user 01-12-2026: "show real source bins") = unpicked, not-cancelled ZGRT_BINPICK lines at their SOURCE
storage type / bin, only for picklists that still have V06 stock in BRONZE.LQUA (LGPLA = picklist no, same plant).
Old stale picklists without V06 stock are not counted. (Until 01-12 pending was the V06 quant itself, bin = picklist.) ETYPE ONE/SIN wave lines are no longer shown.
Status per unit (1 row = 1 unit, MENGE=1): DONE = PICKED 'X' with pick TO, or 'X' by bin-close user DC_BINC* (user
30-11: count DC_BINC as done); SHORT = PICKED 'S' or other 'X' without TO; PENDING = not picked.
Grain of GOLD.PTL_WAVE_STATUS: type x DC x storage type x wave/picklist x zone x bin x crate (CRATE added 01-12-2026). Task 06:30 + 12:30 IST.
Run: python setup_ptl_status.py  (re-runnable)."""
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect  # noqa: E402

T = "V2RETAIL.GOLD.PTL_WAVE_STATUS"
V = "V2RETAIL.PULSE.V_WM_PTL_WAVE_STATUS"
TASK = "V2RETAIL.GOLD.TASK_PTL_WAVE_STATUS"

SELECT = """
WITH od AS (
  SELECT LTRIM(WAVE,'0') AS WAVE, ETYPE, SWERKS, NVL(TRIM(LGTYP),'') AS LGTYP, NVL(TRIM(ZONE_SEC),'') AS ZONE,
    NVL(TRIM(LGPLA),'') AS BIN, LTRIM(ARTICLE,'0') AS ART, LTRIM(TANUM,'0') AS TANUM,
    NVL(TRY_TO_NUMBER(QTY),1) AS QTY, NVL(TRIM(PICKED),'') AS PICKED,
    IFF(NVL(TRIM(PICKED),'') = 'X' AND (NVL(LTRIM(TRIM(PICKED_TO),'0'),'') <> '' OR UPPER(TRIM(PICKED_USER)) LIKE 'DC_BINC%'), 1, 0) AS IS_DONE,
    NVL(TRIM(CRATE),'') AS CRATE
  FROM V2RETAIL.BRONZE.ZWM_WAVE_ZONE_OD
  WHERE ETYPE IN ('PTL','GRT') AND NVL(TRIM(LVORM),'') = '' AND NVL(TRIM(ISCANCELLED),'') = ''),
bsrc AS (
  SELECT LTRIM(PICKLIST,'0') AS PL, LTRIM(ITEM,'0') AS IT, PICKLIST_TYP, SWERKS, LGTYP, LGPLA, TANUM,
    VERME AS QTY_AVAIL, PICKED, P_TANUM, CAN_BY, CAL_TANUM, CREATED_ON, CRATE
  FROM V2RETAIL.GOLD.ZGRT_BINPICK_SAP WHERE LGNUM = 'V2R'
  UNION ALL
  SELECT LTRIM(PICKLIST,'0'), LTRIM(ITEM,'0'), PICKLIST_TYP, SWERKS, LGTYP, LGPLA, TANUM, QTY_AVAIL, PICKED, P_TANUM,
    CAN_BY, CAL_TANUM, NULL, CRATE
  FROM V2RETAIL.BRONZE.ZGRT_BINPICK_OD o
  WHERE LGNUM = 'V2R' AND TRY_TO_NUMBER(PICKLIST) < (SELECT NVL(MIN(TRY_TO_NUMBER(PICKLIST)), 1e12) FROM V2RETAIL.GOLD.ZGRT_BINPICK_SAP)),
bp AS (
  SELECT PL AS WAVE, NVL(TRIM(PICKLIST_TYP),'') AS PTYP, SWERKS, NVL(TRIM(LGTYP),'') AS LGTYP,
    NVL(TRIM(LGPLA),'') AS BIN, LTRIM(TANUM,'0') AS TANUM, NVL(TRY_TO_NUMBER(QTY_AVAIL,18,3),0) AS QTY,
    NVL(TRIM(PICKED),'') AS PICKED,
    IFF(NVL(TRIM(PICKED),'') = 'X' AND NVL(LTRIM(TRIM(P_TANUM),'0'),'') <> '', 1, 0) AS IS_DONE,
    NVL(TRIM(CRATE),'') AS CRATE
  FROM bsrc
  WHERE NVL(TRIM(CAN_BY),'') = '' AND NVL(LTRIM(TRIM(CAL_TANUM),'0'),'') = ''),
wd AS (SELECT LTRIM(WAVE,'0') AS WAVE, TRY_TO_DATE(MIN(ERDAT),'YYYYMMDD') AS D FROM V2RETAIL.BRONZE.ZWM_WAVE_ZONE GROUP BY 1),
bd AS (SELECT WAVE, MIN(D) AS D FROM (
         SELECT LTRIM(PICKLIST,'0') AS WAVE, TRY_TO_DATE(NULLIF(CREATED_ON,'00000000'),'YYYYMMDD') AS D
         FROM V2RETAIL.BRONZE.ZGRT_BINPICK WHERE LGNUM = 'V2R'
         UNION ALL
         SELECT PL, TRY_TO_DATE(NULLIF(CREATED_ON,'00000000'),'YYYYMMDD') FROM bsrc WHERE CREATED_ON IS NOT NULL)
       GROUP BY 1),
miss AS (SELECT 'W' AS SRC, od.WAVE, MIN(TRY_TO_NUMBER(od.TANUM)) AS T FROM od LEFT JOIN wd ON wd.WAVE = od.WAVE
         WHERE wd.D IS NULL GROUP BY 1, 2
         UNION ALL
         SELECT 'B', bp.WAVE, MIN(TRY_TO_NUMBER(bp.TANUM)) FROM bp LEFT JOIN bd ON bd.WAVE = bp.WAVE
         WHERE bd.D IS NULL GROUP BY 1, 2),
lt AS (SELECT m.SRC, m.WAVE, MIN(TRY_TO_DATE(k.BDATU)) AS D FROM miss m
       JOIN V2RETAIL.BRONZE.LTAK k ON k.LGNUM = 'V2R' AND TRY_TO_NUMBER(k.TANUM) = m.T GROUP BY 1, 2),
st AS (SELECT LGTYP, MAX(LTYPT) AS LTYPT FROM V2RETAIL.BRONZE.T301T WHERE LGNUM = 'V2R' AND SPRAS = 'E' GROUP BY 1)
SELECT IFF(od.ETYPE = 'PTL', 'PTL-FRESH', 'PTL-GRT') AS PTL_TYPE,
  od.ETYPE, od.SWERKS AS DC, od.LGTYP AS STORAGE_TYPE, NVL(st.LTYPT,'') AS STORAGE_TYPE_DESC,
  COALESCE(wd.D, lt.D) AS WAVE_DT, od.WAVE, od.ZONE,
  NVL(NULLIF(SPLIT_PART(od.BIN,'-',1),''),'(blank)') AS LOCATION, od.BIN,
  COUNT(DISTINCT od.ART) AS ARTICLES,
  SUM(od.QTY) AS QTY_BGT,
  SUM(IFF(od.IS_DONE = 1, od.QTY, 0)) AS QTY_DONE,
  SUM(IFF(od.IS_DONE = 0 AND od.PICKED IN ('S','X'), od.QTY, 0)) AS QTY_SHORT,
  SUM(IFF(od.PICKED = '', od.QTY, 0)) AS QTY_PENDING,
  CURRENT_TIMESTAMP() AS REFRESHED_AT,
  od.CRATE
FROM od LEFT JOIN wd ON wd.WAVE = od.WAVE LEFT JOIN lt ON lt.SRC = 'W' AND lt.WAVE = od.WAVE
LEFT JOIN st ON st.LGTYP = od.LGTYP
GROUP BY ALL
UNION ALL
SELECT 'PTL-BIN TO BIN', 'BINPICK-' || NVL(NULLIF(bp.PTYP,''),'BIN'), bp.SWERKS, bp.LGTYP, NVL(st.LTYPT,''),
  COALESCE(bd.D, lt.D), bp.WAVE, '',
  NVL(NULLIF(SPLIT_PART(bp.BIN,'-',1),''),'(blank)'), bp.BIN,
  COUNT(*),
  SUM(bp.QTY),
  SUM(bp.QTY),
  0,
  0,
  CURRENT_TIMESTAMP(),
  bp.CRATE
FROM bp LEFT JOIN bd ON bd.WAVE = bp.WAVE LEFT JOIN lt ON lt.SRC = 'B' AND lt.WAVE = bp.WAVE
LEFT JOIN st ON st.LGTYP = bp.LGTYP
WHERE bp.IS_DONE = 1
GROUP BY ALL
UNION ALL
SELECT 'PTL-BIN TO BIN', 'BINPICK-PEND', bp.SWERKS, bp.LGTYP, NVL(st.LTYPT,''),
  COALESCE(bd.D, lt.D), bp.WAVE, '',
  NVL(NULLIF(SPLIT_PART(bp.BIN,'-',1),''),'(blank)'), bp.BIN,
  COUNT(*),
  SUM(bp.QTY),
  0,
  0,
  SUM(bp.QTY),
  CURRENT_TIMESTAMP(),
  bp.CRATE
FROM bp
JOIN (SELECT DISTINCT WERKS, LTRIM(LGPLA,'0') AS WAVE FROM V2RETAIL.BRONZE.LQUA
      WHERE LGNUM = 'V2R' AND LGTYP = 'V06' AND TRY_TO_NUMBER(VERME::STRING,18,3) > 0) v06
  ON v06.WAVE = bp.WAVE AND v06.WERKS = bp.SWERKS
LEFT JOIN bd ON bd.WAVE = bp.WAVE LEFT JOIN lt ON lt.SRC = 'B' AND lt.WAVE = bp.WAVE
LEFT JOIN st ON st.LGTYP = bp.LGTYP
WHERE bp.IS_DONE = 0 AND bp.PICKED = ''
GROUP BY ALL"""

DDL = f"""CREATE TABLE IF NOT EXISTS {T} (
 PTL_TYPE VARCHAR, ETYPE VARCHAR, DC VARCHAR, STORAGE_TYPE VARCHAR, STORAGE_TYPE_DESC VARCHAR, WAVE_DT DATE,
 WAVE VARCHAR, ZONE VARCHAR, LOCATION VARCHAR, BIN VARCHAR, ARTICLES NUMBER, QTY_BGT NUMBER, QTY_DONE NUMBER,
 QTY_SHORT NUMBER, QTY_PENDING NUMBER, REFRESHED_AT TIMESTAMP_LTZ, CRATE VARCHAR)
COMMENT = 'PTL wave pick status (FRESH/GRT/BIN TO BIN) per wave x zone x bin from BRONZE.ZWM_WAVE_ZONE_OD + ZGRT_BINPICK_OD; TASK_PTL_WAVE_STATUS'"""

VIEW = f"""CREATE OR REPLACE VIEW {V} COPY GRANTS
COMMENT = 'DO vs Scanning - picking dashboard - PTL: storage type / location / bin wise DONE vs PENDING qty (GOLD.PTL_WAVE_STATUS)'
AS SELECT PTL_TYPE, DC, STORAGE_TYPE, STORAGE_TYPE || IFF(STORAGE_TYPE_DESC <> '', ' - ' || STORAGE_TYPE_DESC, '') AS STORAGE_TYPE_NM,
  WAVE_DT, TO_VARCHAR(WAVE_DT,'YYYY-MM-DD') AS WAVE_DAY, NVL(TO_VARCHAR(WAVE_DT,'YYYY-MM (MON)'),'(no date)') AS WAVE_MONTH,
  NVL(TO_VARCHAR(YEAR(WAVE_DT)),'(no date)') AS WAVE_YEAR,
  WAVE, ZONE, LOCATION, BIN, NVL(NULLIF(LTRIM(CRATE,'0'),''),'(no crate)') AS CRATE,
  CASE WHEN QTY_PENDING = 0 THEN 'COMPLETED' WHEN QTY_DONE + QTY_SHORT = 0 THEN 'PENDING'  /* was NOT STARTED; renamed 01-12-2026 */ ELSE 'PARTIAL' END AS BIN_STATUS,
  ARTICLES, QTY_BGT, QTY_DONE, QTY_SHORT, QTY_PENDING,
  (SELECT TO_VARCHAR(CONVERT_TIMEZONE('Asia/Kolkata', MAX(REFRESHED_AT)), 'DD-MM-YYYY HH24:MI') FROM {T}) AS LAST_REFRESHED,
  IFF(QTY_DONE > 0, DC || '|' || BIN, NULL) AS BIN_DONE_KEY,
  IFF(QTY_PENDING > 0, DC || '|' || BIN, NULL) AS BIN_PEND_KEY,
  IFF(QTY_PENDING > 0, DATEDIFF(day, WAVE_DT, CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE), NULL) AS PEND_AGE_DAYS  -- bin aging (user 01-12-2026)
  , 'STATUS' AS ROW_SRC
FROM {T}
WHERE DC <> 'DH26'  /* user 01-12-2026: "remove the DH26 site" */
UNION ALL BY NAME
/* Process flow tabs (user 01-12-2026): stock now sitting in each process storage type = qty still to be processed,
   in process sequence, split by FLOW_TYPE = PTL-FRESH / PTL-GRT / PTL-BIN TO BIN (one tab each).
   BRONZE.LQUA (nightly copy of SAP), DH24 / DW01 / DK04. Aging (user 01-12-2026) = days since the quant's LAST MOVEMENT
   = latest confirmed TO (BRONZE.LTAP QDATU) into (NLQNR) or out of (VLQNR) the quant; LQUA WDATU if none.
   Classification of a quant:
   V05  = PTL-FRESH (blocked for store PID by ZSTODO_BCG_1, not yet on any picklist)
   V06  = bin is wave / picklist: wave in ZWM_WAVE_ZONE_OD with any ETYPE 'PTL' line -> FRESH, other wave -> GRT,
          ZGRT_BINPICK picklist -> BIN TO BIN
   crate types (V09 V10 V12 V18 V19 V23 V24 V25 V26) = bin is crate: crate's latest wave in ZWM_WAVE_ZONE_OD
          (CRATE / ZONE_CRATE / HUBSORTING_MAPPED_CRATE), ETYPE 'PTL' -> FRESH else GRT; else ZGRT_BINPICK crate -> BIN TO BIN
   V15 (GRT reverse putaway) / V16 (return putaway staging) -> PTL-GRT only
   V08  = retail reputaway area -> PTL-GRT only; bin GRT-REV = scan pending at zone sort, other bins = rev put pending to bin
   V07  = one shared bin (BIN-PTL): articles of PTL FRESH lines put to wall (MAPPED) w/o HU -> FRESH, rest -> GRT
   Step list per process (SEQ): 'STD' = PTL FRESH note (also used for BIN TO BIN), 'GRT' = PTL GRT location note
   (user 01-12-2026: V06 > V09 > V19 > V23 > V24 > V26 > V10 > V18 > V25, + V07 / V08).
   Quants that match nothing (or whose storage type is not in that process' list) are left out. */
SELECT 'FLOW' AS ROW_SRC, c.DC, c.STORAGE_TYPE, c.STORAGE_TYPE_NM, c.FLOW_TYPE,
  f.STEP AS FLOW_STEP, f.NEXT_ACT AS FLOW_NEXT, c.BIN,
  SUM(c.QTY) AS FLOW_QTY,
  COUNT(DISTINCT c.MATNR) AS FLOW_ARTS,
  c.LAST_MOVE_DT AS FLOW_LAST_MOVE,
  DATEDIFF(day, c.LAST_MOVE_DT, CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE) AS FLOW_AGE_DAYS,
  SUM(c.QTY) * DATEDIFF(day, c.LAST_MOVE_DT, CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE) AS FLOW_QTY_AGE,  /* qty x age -> qty-weighted avg aging */
  CASE WHEN c.LAST_MOVE_DT IS NULL THEN '(no date)'
       WHEN DATEDIFF(day, c.LAST_MOVE_DT, CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE) <= 1 THEN '1) 0-1 days'
       WHEN DATEDIFF(day, c.LAST_MOVE_DT, CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE) <= 3 THEN '2) 2-3 days'
       WHEN DATEDIFF(day, c.LAST_MOVE_DT, CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE) <= 7 THEN '3) 4-7 days'
       WHEN DATEDIFF(day, c.LAST_MOVE_DT, CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE) <= 15 THEN '4) 8-15 days'
       WHEN DATEDIFF(day, c.LAST_MOVE_DT, CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE) <= 30 THEN '5) 16-30 days'
       ELSE '6) 31+ days' END AS FLOW_AGE_BUCKET,
  c.DC || '|' || c.STORAGE_TYPE || '|' || c.BIN AS FLOW_BIN_KEY,
  (SELECT TO_VARCHAR(CONVERT_TIMEZONE('Asia/Kolkata', MAX(LAST_ALTERED)), 'DD-MM-YYYY HH24:MI') || ' (LQUA)'
     FROM V2RETAIL.INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'BRONZE' AND TABLE_NAME = 'LQUA') AS LAST_REFRESHED
FROM (
SELECT q.WERKS AS DC, q.LGTYP AS STORAGE_TYPE,
  q.LGTYP || IFF(NVL(st.LTYPT,'') <> '', ' - ' || st.LTYPT, '') AS STORAGE_TYPE_NM,
  CASE WHEN q.LGTYP = 'V05' THEN 'PTL-FRESH'
       WHEN q.LGTYP = 'V06' THEN CASE WHEN ow.FRESH = 1 THEN 'PTL-FRESH' WHEN ow.K IS NOT NULL THEN 'PTL-GRT'
                                      WHEN bw.K IS NOT NULL THEN 'PTL-BIN TO BIN' END
       WHEN q.LGTYP IN ('V08','V15','V16') THEN 'PTL-GRT'  /* user 01-12-2026: V08 reputaway, V15 GRT reverse putaway, V16 return putaway staging on PTL GRT tab */
       WHEN q.LGTYP = 'V07' THEN IFF(fh.M IS NOT NULL, 'PTL-FRESH', 'PTL-GRT')
       ELSE COALESCE(oc.T, IFF(bc.K IS NOT NULL, 'PTL-BIN TO BIN', NULL)) END AS FLOW_TYPE,
  IFF(q.LGTYP = 'V08', IFF(TRIM(q.LGPLA) = 'GRT-REV', 'V08S', 'V08P'), q.LGTYP) AS STEP_KEY,  /* V08 split by bin */
  q.LGPLA AS BIN, q.MATNR, TRY_TO_NUMBER(q.VERME::STRING,18,3) AS QTY,
  COALESCE(mv.D, TRY_TO_DATE(NULLIF(q.WDATU,'00000000'),'YYYYMMDD')) AS LAST_MOVE_DT
FROM V2RETAIL.BRONZE.LQUA q
LEFT JOIN (SELECT K, MAX(D) AS D FROM (
             SELECT NLQNR AS K, TRY_TO_DATE(NULLIF(QDATU,'00000000'),'YYYYMMDD') AS D FROM V2RETAIL.BRONZE.LTAP
             WHERE LGNUM = 'V2R' AND NLTYP IN ('V05','V06','V07','V08','V09','V10','V12','V15','V16','V18','V19','V23','V24','V25','V26')
             UNION ALL
             SELECT VLQNR, TRY_TO_DATE(NULLIF(QDATU,'00000000'),'YYYYMMDD') FROM V2RETAIL.BRONZE.LTAP
             WHERE LGNUM = 'V2R' AND VLTYP IN ('V05','V06','V07','V08','V09','V10','V12','V15','V16','V18','V19','V23','V24','V25','V26'))
           WHERE NVL(K,'') <> '' GROUP BY 1) mv
  ON mv.K = q.LQNUM  /* last movement date of the quant (aging) */
LEFT JOIN (SELECT LGTYP, MAX(LTYPT) AS LTYPT FROM V2RETAIL.BRONZE.T301T WHERE LGNUM = 'V2R' AND SPRAS = 'E' GROUP BY 1) st
  ON st.LGTYP = q.LGTYP
LEFT JOIN (SELECT SWERKS, LTRIM(WAVE,'0') AS K, MAX(IFF(ETYPE = 'PTL', 1, 0)) AS FRESH
           FROM V2RETAIL.BRONZE.ZWM_WAVE_ZONE_OD GROUP BY 1, 2) ow
  ON ow.SWERKS = q.WERKS AND ow.K = LTRIM(q.LGPLA,'0')
LEFT JOIN (SELECT DISTINCT SWERKS, LTRIM(PICKLIST,'0') AS K FROM V2RETAIL.GOLD.ZGRT_BINPICK_SAP
           UNION SELECT DISTINCT SWERKS, LTRIM(PICKLIST,'0') FROM V2RETAIL.BRONZE.ZGRT_BINPICK_OD) bw
  ON bw.SWERKS = q.WERKS AND bw.K = LTRIM(q.LGPLA,'0')
LEFT JOIN (SELECT SWERKS, C AS K, IFF(ETYPE = 'PTL', 'PTL-FRESH', 'PTL-GRT') AS T FROM (
             SELECT SWERKS, LTRIM(CRATE,'0') AS C, WAVE, ETYPE FROM V2RETAIL.BRONZE.ZWM_WAVE_ZONE_OD WHERE NVL(CRATE,'') <> ''
             UNION ALL SELECT SWERKS, LTRIM(ZONE_CRATE,'0'), WAVE, ETYPE FROM V2RETAIL.BRONZE.ZWM_WAVE_ZONE_OD WHERE NVL(ZONE_CRATE,'') <> ''
             UNION ALL SELECT SWERKS, LTRIM(HUBSORTING_MAPPED_CRATE,'0'), WAVE, ETYPE FROM V2RETAIL.BRONZE.ZWM_WAVE_ZONE_OD
                       WHERE NVL(HUBSORTING_MAPPED_CRATE,'') <> '')
           QUALIFY ROW_NUMBER() OVER (PARTITION BY SWERKS, C ORDER BY TRY_TO_NUMBER(WAVE) DESC) = 1) oc
  ON oc.SWERKS = q.WERKS AND oc.K = LTRIM(q.LGPLA,'0')
LEFT JOIN (SELECT DISTINCT SWERKS, LTRIM(CRATE,'0') AS K FROM V2RETAIL.GOLD.ZGRT_BINPICK_SAP WHERE NVL(CRATE,'') <> ''
           UNION SELECT DISTINCT SWERKS, LTRIM(CRATE,'0') FROM V2RETAIL.BRONZE.ZGRT_BINPICK_OD WHERE NVL(CRATE,'') <> ''
           UNION SELECT DISTINCT SWERKS, LTRIM(HU_CRATE,'0') FROM V2RETAIL.BRONZE.ZGRT_BINPICK_OD WHERE NVL(HU_CRATE,'') <> '') bc
  ON bc.SWERKS = q.WERKS AND bc.K = LTRIM(q.LGPLA,'0')
LEFT JOIN (SELECT DISTINCT SWERKS, LTRIM(ARTICLE,'0') AS M FROM V2RETAIL.BRONZE.ZWM_WAVE_ZONE_OD
           WHERE ETYPE = 'PTL' AND NVL(MAPPED,'') = 'X' AND NVL(EX_HU_ID,'') = '' AND NVL(ISCANCELLED,'') = '') fh
  ON fh.SWERKS = q.WERKS AND fh.M = LTRIM(q.MATNR,'0')
WHERE q.LGNUM = 'V2R' AND q.WERKS IN ('DH24','DW01','DK04') AND TRY_TO_NUMBER(q.VERME::STRING,18,3) > 0
  AND q.LGTYP IN ('V05','V06','V07','V08','V09','V10','V12','V15','V16','V18','V19','V23','V24','V25','V26')
) c
JOIN (SELECT * FROM VALUES 
  ('STD','V05','1. V05 - Blocked for store PID (MSA -> V05, ZSTODO_BCG_1)','Create picklist (V05 -> V06)'),
  ('STD','V06','2. V06 - Picklist / wave created','Pick into crate (V06 -> V09)'),
  ('STD','V09','3. V09 - Picked in crate','Tag crate to pallet at floor staging (V09 -> V10)'),
  ('STD','V10','4. V10 - Crate tagged to pallet','Receive pallet at floor (V10 -> V12)'),
  ('STD','V12','5. V12 - Pallet received at floor','Receive at zone / hub station (V12 -> V18)'),
  ('STD','V18','6. V18 - At zone / hub station','Article putaway: scan crate (V18 -> V25)'),
  ('STD','V25','7. V25 - Putwall WIP HU','Scan article + bora (V25 -> V07)'),
  ('STD','V07','8. V07 - GRT HU creation pending','Close bora / HU'),
  ('GRT','V06','01. V06 - Picklist created / picking pending','Pick into crate (V06 -> V09)'),
  ('GRT','V09','02. V09 - Picked in crate','Tag crate with pallet (V09 -> V19)'),
  ('GRT','V19','03. V19 - Crate tagged to pallet for hub sort','Receive pallet at hub sorting (V19 -> V23)'),
  ('GRT','V23','04. V23 - Pallet received at hub station','Hub sorting - scan crate (V23 -> V24)'),
  ('GRT','V24','05. V24 - In hub sorting area','Close HU at hub sorting (V24 -> V26)'),
  ('GRT','V26','06. V26 - Crate closed at HU (hub sorting)','Tag crate with pallet (V26 -> V10)'),
  ('GRT','V10','07. V10 - Crate tagged to pallet','Receive pallet at store sorting (V10 -> V18)'),
  ('GRT','V18','08. V18 - Pallet received at store sorting','Crate scan at store sorting (V18 -> V25)'),
  ('GRT','V25','09. V25 - Store sorting putwall','Crate allow for store sorting putaway (V25 -> V07)'),
  ('GRT','V07','10. V07 - GRT HU creation pending','Close bora / HU'),
  ('GRT','V08S','11a. V08 - Scan pending at zone sort (bin GRT-REV)','Scan at zone sort'),
  ('GRT','V08P','11b. V08 - Rev put pending to bin','Reputaway to storage bin'),
  ('GRT','V15','12. V15 - GRT reverse putaway','Reverse putaway to storage bin'),
  ('GRT','V16','13. V16 - Return putaway staging area','Return putaway to storage bin')) f(SEQ, LGTYP, STEP, NEXT_ACT)
  ON f.SEQ = IFF(c.FLOW_TYPE = 'PTL-GRT', 'GRT', 'STD') AND f.LGTYP = c.STEP_KEY
WHERE c.FLOW_TYPE IS NOT NULL
GROUP BY ALL
UNION ALL BY NAME
SELECT 'FLOW' AS ROW_SRC, d.DC, t.FLOW_TYPE, LEFT(f.LGTYP,3) AS STORAGE_TYPE, LEFT(f.LGTYP,3) AS STORAGE_TYPE_NM, f.STEP AS FLOW_STEP,
  f.NEXT_ACT AS FLOW_NEXT, 0 AS FLOW_QTY, 0 AS FLOW_ARTS, '(no stock)' AS FLOW_AGE_BUCKET
FROM (SELECT * FROM VALUES ('DH24'), ('DW01'), ('DK04')) d(DC)
CROSS JOIN (SELECT * FROM VALUES ('PTL-FRESH'), ('PTL-GRT'), ('PTL-BIN TO BIN')) t(FLOW_TYPE)
JOIN (SELECT * FROM VALUES 
  ('STD','V05','1. V05 - Blocked for store PID (MSA -> V05, ZSTODO_BCG_1)','Create picklist (V05 -> V06)'),
  ('STD','V06','2. V06 - Picklist / wave created','Pick into crate (V06 -> V09)'),
  ('STD','V09','3. V09 - Picked in crate','Tag crate to pallet at floor staging (V09 -> V10)'),
  ('STD','V10','4. V10 - Crate tagged to pallet','Receive pallet at floor (V10 -> V12)'),
  ('STD','V12','5. V12 - Pallet received at floor','Receive at zone / hub station (V12 -> V18)'),
  ('STD','V18','6. V18 - At zone / hub station','Article putaway: scan crate (V18 -> V25)'),
  ('STD','V25','7. V25 - Putwall WIP HU','Scan article + bora (V25 -> V07)'),
  ('STD','V07','8. V07 - GRT HU creation pending','Close bora / HU'),
  ('GRT','V06','01. V06 - Picklist created / picking pending','Pick into crate (V06 -> V09)'),
  ('GRT','V09','02. V09 - Picked in crate','Tag crate with pallet (V09 -> V19)'),
  ('GRT','V19','03. V19 - Crate tagged to pallet for hub sort','Receive pallet at hub sorting (V19 -> V23)'),
  ('GRT','V23','04. V23 - Pallet received at hub station','Hub sorting - scan crate (V23 -> V24)'),
  ('GRT','V24','05. V24 - In hub sorting area','Close HU at hub sorting (V24 -> V26)'),
  ('GRT','V26','06. V26 - Crate closed at HU (hub sorting)','Tag crate with pallet (V26 -> V10)'),
  ('GRT','V10','07. V10 - Crate tagged to pallet','Receive pallet at store sorting (V10 -> V18)'),
  ('GRT','V18','08. V18 - Pallet received at store sorting','Crate scan at store sorting (V18 -> V25)'),
  ('GRT','V25','09. V25 - Store sorting putwall','Crate allow for store sorting putaway (V25 -> V07)'),
  ('GRT','V07','10. V07 - GRT HU creation pending','Close bora / HU'),
  ('GRT','V08S','11a. V08 - Scan pending at zone sort (bin GRT-REV)','Scan at zone sort'),
  ('GRT','V08P','11b. V08 - Rev put pending to bin','Reputaway to storage bin'),
  ('GRT','V15','12. V15 - GRT reverse putaway','Reverse putaway to storage bin'),
  ('GRT','V16','13. V16 - Return putaway staging area','Return putaway to storage bin')) f(SEQ, LGTYP, STEP, NEXT_ACT) ON f.SEQ = IFF(t.FLOW_TYPE = 'PTL-GRT', 'GRT', 'STD')"""

TASK_SQL = f"""CREATE OR REPLACE TASK {TASK} WAREHOUSE = V2_WH
SCHEDULE = 'USING CRON 30 6,12 * * * Asia/Kolkata'
COMMENT = 'DO vs Scanning PTL dashboard: rebuild GOLD.PTL_WAVE_STATUS from BRONZE.ZWM_WAVE_ZONE_OD (setup_ptl_status.py)'
AS INSERT OVERWRITE INTO {T} {SELECT}"""


def main():
    con = connect()
    cur = con.cursor()
    cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    cur.execute("USE WAREHOUSE V2_WH")
    cur.execute(DDL)
    cur.execute(f"ALTER TABLE {T} ADD COLUMN IF NOT EXISTS CRATE VARCHAR")
    cur.execute(f"INSERT OVERWRITE INTO {T} {SELECT}")
    print("rows", cur.rowcount)
    cur.execute(VIEW)
    cur.execute(f"GRANT SELECT ON VIEW {V} TO ROLE PULSE_SVC_ROLE")
    cur.execute(TASK_SQL)
    cur.execute(f"ALTER TASK {TASK} RESUME")
    cur.execute(f"""SELECT PTL_TYPE, DC, STORAGE_TYPE_NM, COUNT(*), SUM(QTY_BGT), SUM(QTY_DONE), SUM(QTY_SHORT), SUM(QTY_PENDING),
      MIN(WAVE_DT), MAX(WAVE_DT), SUM(IFF(WAVE_DT IS NULL, QTY_BGT, 0)), MAX(LAST_REFRESHED) FROM {V} GROUP BY ALL ORDER BY 1, 2""")
    for r in cur.fetchall():
        print(r)


if __name__ == "__main__":
    main()
