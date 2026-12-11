-- =====================================================================================================================
-- No direct SAP pulls for the Retail Ops Dashboard: GRT BGT and V01 now read only Snowflake's nightly SAP copies.
-- 11-Dec-2026 (user: "fetch from Snowflake, not direct from SAP").           ALREADY APPLIED as ACCOUNTADMIN (MCP connection).
-- =====================================================================================================================
-- Before
--   GRT BGT VS ACT : GOLD.TASK_SAP_MARD_GRT called GOLD.SP_SAP_MARD_GRT('T2', true) on the 1st-3rd, which pulled SAP MARD +
--                    MARDH per store through sap-api (RFC_MASTER LOAD_SAP_MARD_GRT_ST / LOAD_SAP_MARDH_GRT).
--   V01>1DAY'S     : GOLD.TASK_LQUA_V01_SDC_INTRADAY pulled SAP LQUA (V01, warehouse SDC) hourly 07-23 IST through sap-api
--                    into BRONZE.SAP_LQUA_V01_SDC; SILVER.V_V01_STK_REPORT preferred that copy over the nightly BRONZE.LQUA.
-- After
--   GRT BGT VS ACT : GOLD.SP_GRT_BGT_FREEZE_SF() freezes PULSE.RODASH_GRT_BGT_MB52 for the month from the nightly
--                    BRONZE.MARD (MB52 stock, ~01:05 IST): locations 0001/0006/0017, season S (ZMC_MASTER), T2 stores.
--                    It skips a month already frozen and waits until BRONZE.MARD was reloaded on or after the 1st.
--                    GOLD.TASK_GRT_BGT_FREEZE_SF runs it hourly at :15, 02-23 IST, on the 1st-3rd.
--                    December 2026 stays as frozen on 10-Dec from SAP (16,65,305; MARDH is not in Snowflake, so a
--                    mid-month re-freeze from the nightly copy would give today's stock, not the 1st's).
--                    Checked: nightly MARD 13,39,995 vs the 10-Dec direct pull 13,48,934 (235 stores, one day apart).
--   V01>1DAY'S     : SILVER.V_V01_STK_REPORT reads BRONZE.LQUA only (nightly, ~01:00 IST). The card shows the 1 AM stock
--                    all day, so it will not match live LX03 during the day.
--   Stopped        : TASK_SAP_MARD_GRT and TASK_LQUA_V01_SDC_INTRADAY suspended; RFC_MASTER LOAD_SAP_MARD_GRT,
--                    LOAD_SAP_MARD_GRT_ST, LOAD_SAP_MARDH_GRT, LOAD_SAP_LQUA_V01_SDC set Inactive. Old procedures and
--                    BRONZE copies are kept (unused) for rollback.

create or replace procedure V2RETAIL.GOLD.SP_GRT_BGT_FREEZE_SF()
returns varchar
language sql
comment = 'GRT BGT VS ACT cards: freezes PULSE.RODASH_GRT_BGT_MB52 for the current IST month from the nightly Snowflake copy BRONZE.MARD (MB52 stock, 0001/0006/0017, season S, T2 stores). No SAP call. Skips a month already frozen, and waits until BRONZE.MARD has been reloaded on or after the 1st. Replaces GOLD.SP_SAP_MARD_GRT (direct SAP). 11-Dec-2026.'
execute as owner
as
$$
declare
  mon date default date_trunc('month', convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz)::date;
  done_n number;
  mard_at timestamp_ntz;
  n number;
begin
  select count(*) into :done_n from V2RETAIL.PULSE.RODASH_GRT_BGT_MB52 where MON = :mon;
  if (done_n > 0) then
    return 'already frozen for ' || mon::varchar || ' (' || done_n || ' stores)';
  end if;
  select convert_timezone('Asia/Kolkata', LAST_ALTERED)::timestamp_ntz into :mard_at
    from V2RETAIL.INFORMATION_SCHEMA.TABLES where TABLE_SCHEMA = 'BRONZE' and TABLE_NAME = 'MARD';
  if (mard_at < mon::timestamp_ntz) then
    return 'BRONZE.MARD last loaded ' || mard_at::varchar || ' IST, before ' || mon::varchar || ' - waiting for the nightly load';
  end if;
  insert into V2RETAIL.PULSE.RODASH_GRT_BGT_MB52 (MON, STORE_CODE, Q0001, Q0006, Q0017, BGT, SOURCE, FROZEN_AT)
  with t2 as (
    select distinct ST_CD ST from V2RETAIL.PULSE.V_BI_MRST_ONE_LINER
    where AS_OF = (select max(AS_OF) from V2RETAIL.PULSE.V_BI_MRST_ONE_LINER) and ZONE_CODE ilike 'T2-%'
  ), k as (
    select WERKS W, LGORT L, ltrim(MATNR, '0') AN,
           iff(endswith(trim(LABST), '-'), -try_to_decimal(rtrim(trim(LABST), '-'), 18, 3), try_to_decimal(trim(LABST), 18, 3)) Q
    from V2RETAIL.BRONZE.MARD
    where LGORT in ('0001', '0006', '0017') and WERKS in (select ST from t2)
  ), s as (
    select distinct ltrim(a.MATNR, '0') AN from V2RETAIL.BRONZE.MARA a join V2RETAIL.BRONZE.ZMC_MASTER z on z.MATKL = a.MATKL where z.SEASON = 'S'
  )
  select :mon, k.W, sum(iff(k.L = '0001', k.Q, 0)), sum(iff(k.L = '0006', k.Q, 0)), sum(iff(k.L = '0017', k.Q, 0)), sum(k.Q),
         'Snowflake BRONZE.MARD nightly copy loaded ' || to_varchar(:mard_at, 'YYYY-MM-DD HH24:MI') || ' IST',
         convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz
  from k join s on s.AN = k.AN
  where k.Q <> 0
  group by k.W;
  n := sqlrowcount;
  return 'froze ' || mon::varchar || ': ' || n || ' stores from BRONZE.MARD (' || mard_at::varchar || ' IST)';
end;
$$;

create or replace task V2RETAIL.GOLD.TASK_GRT_BGT_FREEZE_SF
  warehouse = V2_WH
  schedule = 'USING CRON 15 2-23 1-3 * * Asia/Kolkata'
  comment = 'GRT BGT VS ACT cards: hourly at :15 IST, 02-23 h on the 1st-3rd of every month, freeze PULSE.RODASH_GRT_BGT_MB52 from the nightly Snowflake copy BRONZE.MARD (no SAP call). Skips a month already frozen. Replaces GOLD.TASK_SAP_MARD_GRT (direct SAP, suspended). 11-Dec-2026.'
  as call V2RETAIL.GOLD.SP_GRT_BGT_FREEZE_SF();
alter task V2RETAIL.GOLD.TASK_GRT_BGT_FREEZE_SF resume;

alter task V2RETAIL.GOLD.TASK_SAP_MARD_GRT suspend;
alter task V2RETAIL.GOLD.TASK_LQUA_V01_SDC_INTRADAY suspend;
update V2RETAIL.GOLD.RFC_MASTER set STATUS = 'Inactive', UPDATED_BY = 'shubham-claude'
 where RFC_CODE in ('LOAD_SAP_MARD_GRT', 'LOAD_SAP_MARD_GRT_ST', 'LOAD_SAP_MARDH_GRT', 'LOAD_SAP_LQUA_V01_SDC');

-- SILVER.V_V01_STK_REPORT: the "q" CTE is now only
--   select LGNUM, WERKS, LGORT, LGTYP, LGPLA, MATNR, CHARG, MEINS, GESME, VERME, EINME, AUSME, TRAME, WDATU, VBELN, LQNUM
--   from V2RETAIL.BRONZE.LQUA where LGTYP = 'V01'
-- (created with COPY GRANTS; the select list and joins are unchanged - see GET_DDL for the live text), then the three
-- V01 dynamic tables (GOLD.DT_V01_PENDING, DT_V01_DLV_HU, DT_V01_PENDING_HU) were refreshed.
-- Checked after: SDC V01 quants 1,87,452 (= nightly LQUA); dashboard V01>1DAY'S 3,10,417 qty / 7,498 HU / 7.38 Cr.

-- Rollback (back to direct SAP):
--   alter task V2RETAIL.GOLD.TASK_GRT_BGT_FREEZE_SF suspend;  alter task V2RETAIL.GOLD.TASK_SAP_MARD_GRT resume;
--   alter task V2RETAIL.GOLD.TASK_LQUA_V01_SDC_INTRADAY resume;
--   update V2RETAIL.GOLD.RFC_MASTER set STATUS = 'Active' where RFC_CODE in ('LOAD_SAP_MARD_GRT_ST', 'LOAD_SAP_MARDH_GRT', 'LOAD_SAP_LQUA_V01_SDC');
--   re-create SILVER.V_V01_STK_REPORT from snowflake/v01-pending/03_v01_store_lqua_intraday.sql.
