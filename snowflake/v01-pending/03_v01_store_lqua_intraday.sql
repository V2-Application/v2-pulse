-- =====================================================================================================================
-- V01 store stock (LX03, storage type V01) refreshed hourly from SAP.                    RUN 09-Dec-2026 ~14:30-14:50 IST
-- ALREADY APPLIED as ACCOUNTADMIN (MCP connection) - do not run again unless re-deploying.
-- =====================================================================================================================
-- Why
--   SILVER.V_V01_STK_REPORT read BRONZE.LQUA, which the nightly SAP sync (SAP_SYNC_SVC, "dot24-cron") reloads once a
--   day: starts ~00:05 IST, done ~01:12 IST. GOLD.DT_V01_PENDING refreshes every 2 h but kept re-reading that 1 AM copy,
--   so the Retail Ops Dashboard V01>1DAY'S card did not match LX03 during the day.
--   09-Dec-2026 ~14:00: card APP+GM 6.70 lakh vs LX03 ~6.10 lakh. Store HO24: Snowflake 10,881, live SAP 8,218 - every
--   live quant was in the 1 AM copy; 482 APP/GM quants had been cleared after it. No duplicates, no wrong segments.
--
-- Fix
--   1. BRONZE.SAP_LQUA_V01_SDC: LQUA where LGNUM = 'SDC' and LGTYP = 'V01' (every store is in warehouse SDC;
--      ~1.9 lakh rows vs 49 lakh for full LQUA), loaded by sap-api from GOLD.RFC_MASTER 'LOAD_SAP_LQUA_V01_SDC'.
--      sap-api keeps SAP leading zeros on MATNR/LQNUM; the view strips them like the nightly copy.
--   2. GOLD.SP_LQUA_V01_SDC_INTRADAY: calls sap-api, waits for a new _BATCH_ID (same pattern as
--      GOLD.SP_SAP_EINA_FABRIC_LOAD). First run 14:31-14:41 IST: 187,910 quants, 453 plants.
--   3. SILVER.V_V01_STK_REPORT: SDC rows come from the hourly copy when it is newer than the last successful nightly
--      LQUA load (BRONZE.SYNC_LOG) and has >= half its SDC rows; otherwise (and for hubs/DCs) from BRONZE.LQUA.
--      So a failed hourly pull falls back to the nightly data instead of emptying the card.
--   4. GOLD.TASK_LQUA_V01_SDC_INTRADAY: hourly 07:00-23:00 IST, pull + refresh the three V01 dynamic tables.
--
-- Checked after (14:46 IST): HO24 APP+GM 8,147 (= live SAP); stores APP+GM 5,96,432, >1 day 3,64,243, HUs 8,640.
-- Local dashboard card: 3,61,941 >1 day qty / 8,593 HU / 8.78 Cr / 5,94,130 total.
-- =====================================================================================================================

use role ACCOUNTADMIN;

create table if not exists V2RETAIL.BRONZE.SAP_LQUA_V01_SDC (
  MANDT varchar, LGNUM varchar, LQNUM varchar, MATNR varchar, WERKS varchar, LGORT varchar, CHARG varchar, BESTQ varchar, SOBKZ varchar,
  LGTYP varchar, LGPLA varchar, MEINS varchar, GESME varchar, VERME varchar, EINME varchar, AUSME varchar, TRAME varchar, WDATU varchar, VBELN varchar,
  _LOADED_AT timestamp_ntz, _BATCH_ID varchar, _SOURCE_SYSTEM varchar, _BUSINESS_DATE date)
comment = 'Intraday copy of SAP LQUA for storage type V01 in warehouse SDC (all stores), loaded through sap-api (GOLD.RFC_MASTER LOAD_SAP_LQUA_V01_SDC) by GOLD.SP_LQUA_V01_SDC_INTRADAY every hour 07-23 IST. Read by SILVER.V_V01_STK_REPORT when newer than the nightly BRONZE.LQUA. 09-Dec-2026.';

insert into V2RETAIL.GOLD.RFC_MASTER (RFC_CODE, RFC_FUNCTION_NAME, DISPLAY_NAME, DESCRIPTION, DEPARTMENT, SAP_MODULE, SOURCE_SYSTEM, TARGET_SYSTEM, TARGET_TABLE, SAP_RETURN_TABLE, EXECUTION_PATTERN, WRITE_MODE, BULK_BATCH_SIZE, TIMEOUT_SECONDS, MAX_RETRY, RETRY_DELAY_SEC, STATUS, EXECUTION_TYPE, SCHEDULE_DESC, OWNER, SAP_CONNECTION_ID, CREATED_BY, UPDATED_BY, IS_DELETED, TARGET_SCHEMA, MAX_WINDOW_DAYS, SOURCE_TABLE, FIELD_LIST, LOAD_MODE, FILTER_CLAUSE, REQUIRES_FILTER)
select 'LOAD_SAP_LQUA_V01_SDC', 'RFC_READ_TABLE', 'Store V01 bin stock (LQUA, LX03) - intraday',
 'LQUA storage type V01 in warehouse SDC (all stores) for the Retail Ops Dashboard V01>1DAY card; hourly 07-23 IST via GOLD.SP_LQUA_V01_SDC_INTRADAY',
 'Retail', 'WM', 'SAP', 'Snowflake', 'SAP_LQUA_V01_SDC', 'DATA', 'TableDump', 'Overwrite', 0, 1800, 0, 30, 'Active', 'Manual',
 'Hourly 07-23 IST by Snowflake task GOLD.TASK_LQUA_V01_SDC_INTRADAY (not the 05:00 master load)', 'shubham', SAP_CONNECTION_ID, 'shubham-claude', 'shubham-claude', IS_DELETED, 'BRONZE', 1, 'LQUA',
 'MANDT,LGNUM,LQNUM,MATNR,WERKS,LGORT,CHARG,BESTQ,SOBKZ,LGTYP,LGPLA,MEINS,GESME,VERME,EINME,AUSME,TRAME,WDATU,VBELN', 'full',
 'LGNUM = ''SDC'' AND LGTYP = ''V01''', 1
from V2RETAIL.GOLD.RFC_MASTER where RFC_CODE = 'LOAD_SAP_DD03_LQUA'
  and not exists (select 1 from V2RETAIL.GOLD.RFC_MASTER where RFC_CODE = 'LOAD_SAP_LQUA_V01_SDC');

create or replace procedure V2RETAIL.GOLD.SP_LQUA_V01_SDC_INTRADAY()
returns varchar
language python
runtime_version = '3.11'
packages = ('snowflake-snowpark-python','requests')
handler = 'run'
external_access_integrations = (EAI_SAP_API)
secrets = ('rfckey'=V2RETAIL.GOLD.SAP_API_RFC_KEY)
comment = 'Intraday load of BRONZE.SAP_LQUA_V01_SDC (LQUA, storage type V01, warehouse SDC = all stores) through sap-api /api/execute/LOAD_SAP_LQUA_V01_SDC/sync (GOLD.RFC_MASTER). Waits for a new _BATCH_ID. Run hourly by GOLD.TASK_LQUA_V01_SDC_INTRADAY. 09-Dec-2026.'
execute as owner
as
$$
import time, requests, _snowflake
HOST = 'https://sap-api.v2retail.net/api/'
CODE = 'LOAD_SAP_LQUA_V01_SDC'
def state(session):
    r = session.sql("SELECT COUNT(*) N, MAX(_BATCH_ID) B FROM V2RETAIL.BRONZE.SAP_LQUA_V01_SDC").collect()[0]
    return int(r['N']), r['B']
def run(session):
    key = _snowflake.get_generic_secret_string('rfckey')
    h = {'X-RFC-Key': key, 'Content-Type': 'application/json'}
    try:
        refresh = str(requests.post(HOST + 'catalog/refresh', headers=h, data='{}', timeout=60).status_code)
    except Exception as e:
        refresh = 'ERR ' + str(e)[:80]
    time.sleep(5)
    n0, b0 = state(session)
    http, msg = None, ''
    for attempt in range(3):
        try:
            r = requests.post(HOST + 'execute/' + CODE + '/sync', headers=h, data='{}', timeout=110)
            http, msg = r.status_code, r.text[:300]
            if http in (429, 409):
                time.sleep(30); continue
            break
        except requests.exceptions.Timeout:
            http, msg = 'TIMEOUT', 'client timeout - load keeps running on sap-api'; break
        except Exception as e:
            http, msg = 'ERR', str(e)[:300]; time.sleep(10)
    deadline = time.time() + 25 * 60
    while time.time() < deadline and http != 404:
        n, b = state(session)
        if n > 0 and b is not None and b != b0:
            return 'catalog ' + refresh + ' | LOADED ' + str(n) + ' rows, batch ' + str(b)
        time.sleep(20)
    raise Exception('catalog ' + refresh + ' | NOT LOADED (http ' + str(http) + ': ' + str(msg)[:200] + ')')
$$;

create or replace view V2RETAIL.SILVER.V_V01_STK_REPORT copy grants
comment = 'V01 quants (LX03, storage type V01). Stores (warehouse SDC) come from BRONZE.SAP_LQUA_V01_SDC, the hourly sap-api copy, whenever it is newer than the nightly BRONZE.LQUA load and has at least half its SDC rows; otherwise, and for hubs/DCs, from the nightly BRONZE.LQUA. 09-Dec-2026.'
as
with nightly_end as (
  select max(ENDED_AT) e from V2RETAIL.BRONZE.SYNC_LOG where TABLE_NAME = 'LQUA' and STATUS = 'SUCCESS'   -- UTC wall clock
), intraday as (
  select convert_timezone('America/Los_Angeles', 'UTC', max(_LOADED_AT)) l, count(*) n from V2RETAIL.BRONZE.SAP_LQUA_V01_SDC   -- _LOADED_AT is LA wall clock
), nightly_sdc as (
  select count(*) n from V2RETAIL.BRONZE.LQUA where LGNUM = 'SDC' and LGTYP = 'V01'
), pick as (
  select (i.l > ne.e and i.n >= 0.5 * ns.n) use_intraday from intraday i, nightly_end ne, nightly_sdc ns
), q as (
  select LGNUM, WERKS, LGORT, LGTYP, LGPLA, MATNR, CHARG, MEINS, GESME, VERME, EINME, AUSME, TRAME, WDATU, VBELN, LQNUM
  from V2RETAIL.BRONZE.LQUA
  where LGTYP = 'V01' and not (LGNUM = 'SDC' and (select use_intraday from pick))
  union all
  select LGNUM, WERKS, LGORT, LGTYP, LGPLA, ltrim(MATNR, '0'), CHARG, MEINS, GESME, VERME, EINME, AUSME, TRAME, WDATU, VBELN, ltrim(LQNUM, '0')
  from V2RETAIL.BRONZE.SAP_LQUA_V01_SDC
  where LGTYP = 'V01' and (select use_intraday from pick)
)
SELECT
    q.LGNUM                                   AS WHSE,
    q.WERKS                                   AS PLANT,
    s.STORE_NAME                              AS PLANT_NAME,
    q.LGORT                                   AS SLOC,
    q.LGTYP                                   AS STORAGE_TYPE,
    q.LGPLA                                   AS BIN,
    LEFT(q.LGPLA,1)                           AS SECTION,
    SUBSTR(q.LGPLA,2,1)                       AS FLOOR,
    TRY_TO_NUMBER(LTRIM(q.MATNR,'0'))         AS ARTICLE,
    p.ARTICLE_DESC                            AS ARTICLE_DESC,
    p.SEG                                     AS SEG,
    p.DIV                                     AS DIV,
    p.MC_CODE                                 AS MC_CODE,
    p.MC_DESC                                 AS MC_DESC,
    p.MRP                                     AS MRP,
    q.CHARG                                   AS BATCH,
    q.MEINS                                   AS UOM,
    TRY_TO_DECIMAL(q.GESME,18,3)              AS TOTAL_QTY,
    TRY_TO_DECIMAL(q.VERME,18,3)              AS AVAILABLE_QTY,
    TRY_TO_DECIMAL(q.EINME,18,3)              AS QTY_TO_PUTAWAY,
    TRY_TO_DECIMAL(q.AUSME,18,3)              AS QTY_TO_PICK,
    TRY_TO_DECIMAL(q.TRAME,18,3)              AS QTY_IN_TRANSFER,
    ROUND(TRY_TO_DECIMAL(q.GESME,18,3) * NULLIF(p.MRP,0), 2) AS STOCK_VALUE_MRP,
    TRY_TO_DATE(q.WDATU,'YYYYMMDD')           AS GR_DATE,
    DATEDIFF('day', TRY_TO_DATE(q.WDATU,'YYYYMMDD'), CURRENT_DATE()) AS AGEING_DAYS,
    q.VBELN                                   AS DELIVERY,
    q.LQNUM                                   AS QUANT
FROM q
LEFT JOIN V2RETAIL.SILVER.V_DIM_PRODUCT_V2 p ON p.MATNR      = q.MATNR
LEFT JOIN V2RETAIL.SILVER.DIM_STORE_V2     s ON s.STORE_CODE = q.WERKS;

create or replace task V2RETAIL.GOLD.TASK_LQUA_V01_SDC_INTRADAY
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 0 7-23 * * * Asia/Kolkata'
  user_task_timeout_ms = 2700000
  comment = 'Hourly 07-23 IST: pull store V01 quants (LQUA, LX03) from SAP into BRONZE.SAP_LQUA_V01_SDC, then refresh the V01 dynamic tables so the Retail Ops Dashboard V01>1DAY card matches LX03 within the hour. 09-Dec-2026.'
as
begin
  call V2RETAIL.GOLD.SP_LQUA_V01_SDC_INTRADAY();
  alter dynamic table V2RETAIL.GOLD.DT_V01_PENDING refresh;
  alter dynamic table V2RETAIL.GOLD.DT_V01_DLV_HU refresh;
  alter dynamic table V2RETAIL.GOLD.DT_V01_PENDING_HU refresh;
end;
alter task V2RETAIL.GOLD.TASK_LQUA_V01_SDC_INTRADAY resume;

-- ---------------------------------------------------------------------------------------------------------------------
-- Rollback (back to the nightly copy only):
--   alter task V2RETAIL.GOLD.TASK_LQUA_V01_SDC_INTRADAY suspend;
--   truncate table V2RETAIL.BRONZE.SAP_LQUA_V01_SDC;   -- the view then falls back to BRONZE.LQUA by itself
--   alter dynamic table V2RETAIL.GOLD.DT_V01_PENDING refresh;  (and DT_V01_DLV_HU, DT_V01_PENDING_HU)
-- ---------------------------------------------------------------------------------------------------------------------
