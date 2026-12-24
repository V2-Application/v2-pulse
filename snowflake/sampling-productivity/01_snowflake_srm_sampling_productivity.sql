-- =====================================================================================
-- SAMPLING PRODUCTIVITY -> Snowflake (run in Snowflake as DATA_PLATFORM_ADMIN). 24-Dec-2026.
--
-- Source: SRM (Supabase v2srm) public.sampling_productivity, entered on
-- srm.v2retail.com /presentations/sampling-productivity. Digital form of
-- "SAMPLING PRODUCTIVITY REPORT IN PULSE.xlsx" (DETAIL SHEET + ONE LINER).
--
-- Landing table for edge function push-srm-reports-to-snowflake lane `sampling`
-- (RPC export_sampling_productivity_v1). `replace` lane: each run replaces the whole table
-- with the latest copy (the Supabase table already keeps every day, so no daily snapshots).
-- It is a companion of `pp`, so cron push-srm-pp-to-snowflake runs it at
-- 07:30 / 10:30 / 13:30 / 16:30 IST.
--
-- Column order = SNAPSHOT_DATE, the lane's cols in SPEC order, LOADED_AT.
-- =====================================================================================

create table if not exists V2RETAIL.BRONZE.SRM_SAMPLING_PRODUCTIVITY (
  SNAPSHOT_DATE    DATE,
  ENTRY_ID         VARCHAR,
  ENTRY_DATE       DATE,
  ENTRY_MONTH      VARCHAR,        -- YYYY-MM
  PROCESS          VARCHAR,
  MP_NAME          VARCHAR,
  BGT_QTY          NUMBER(12,2),
  ACT_QTY          NUMBER(12,2),
  EFF_PCT          NUMBER(8,2),    -- ACT / BGT * 100, NULL when BGT = 0
  REMARKS          VARCHAR,
  STYLE_COUNT      NUMBER,
  PHOTO_COUNT      NUMBER,
  STYLE_NOS        VARCHAR,        -- style numbers in entry order, comma separated
  STYLES_JSON      VARCHAR,        -- [{"style_no","photo_url","photo_path"}] (photos: https://files.v2retail.net/sampling-productivity/...)
  ENTERED_BY       VARCHAR,
  CREATED_AT       TIMESTAMP_TZ,
  UPDATED_AT       TIMESTAMP_TZ,
  LOADED_AT        TIMESTAMP_NTZ
)
comment = 'SRM Sampling Productivity: date x process x MP (manpower) BGT vs ACT qty, Eff %, styles + photos. Latest full copy of Supabase v2srm public.sampling_productivity, pushed by edge fn push-srm-reports-to-snowflake lane sampling (RPC export_sampling_productivity_v1). Added 24-Dec-2026 for the V2Pulse SAMPLING PRODUCTIVITY reports.';

grant select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_SAMPLING_PRODUCTIVITY to role SRM_PUSH_RW;

-- DETAIL SHEET: one row per date x process x MP, STYLE 1..25 split out of STYLE_NOS.
create or replace view V2RETAIL.PULSE.V_SRM_SAMPLING_PRODUCTIVITY as
select
  ENTRY_DATE, ENTRY_MONTH, PROCESS, MP_NAME, BGT_QTY, ACT_QTY, EFF_PCT, REMARKS,
  STYLE_COUNT, PHOTO_COUNT, STYLE_NOS,
  nullif(split_part(STYLE_NOS, ',', 1), '')  as STYLE_1,
  nullif(split_part(STYLE_NOS, ',', 2), '')  as STYLE_2,
  nullif(split_part(STYLE_NOS, ',', 3), '')  as STYLE_3,
  nullif(split_part(STYLE_NOS, ',', 4), '')  as STYLE_4,
  nullif(split_part(STYLE_NOS, ',', 5), '')  as STYLE_5,
  nullif(split_part(STYLE_NOS, ',', 6), '')  as STYLE_6,
  nullif(split_part(STYLE_NOS, ',', 7), '')  as STYLE_7,
  nullif(split_part(STYLE_NOS, ',', 8), '')  as STYLE_8,
  nullif(split_part(STYLE_NOS, ',', 9), '')  as STYLE_9,
  nullif(split_part(STYLE_NOS, ',', 10), '') as STYLE_10,
  nullif(split_part(STYLE_NOS, ',', 11), '') as STYLE_11,
  nullif(split_part(STYLE_NOS, ',', 12), '') as STYLE_12,
  nullif(split_part(STYLE_NOS, ',', 13), '') as STYLE_13,
  nullif(split_part(STYLE_NOS, ',', 14), '') as STYLE_14,
  nullif(split_part(STYLE_NOS, ',', 15), '') as STYLE_15,
  nullif(split_part(STYLE_NOS, ',', 16), '') as STYLE_16,
  nullif(split_part(STYLE_NOS, ',', 17), '') as STYLE_17,
  nullif(split_part(STYLE_NOS, ',', 18), '') as STYLE_18,
  nullif(split_part(STYLE_NOS, ',', 19), '') as STYLE_19,
  nullif(split_part(STYLE_NOS, ',', 20), '') as STYLE_20,
  nullif(split_part(STYLE_NOS, ',', 21), '') as STYLE_21,
  nullif(split_part(STYLE_NOS, ',', 22), '') as STYLE_22,
  nullif(split_part(STYLE_NOS, ',', 23), '') as STYLE_23,
  nullif(split_part(STYLE_NOS, ',', 24), '') as STYLE_24,
  nullif(split_part(STYLE_NOS, ',', 25), '') as STYLE_25,
  STYLES_JSON, ENTERED_BY, CREATED_AT, UPDATED_AT, LOADED_AT
from V2RETAIL.BRONZE.SRM_SAMPLING_PRODUCTIVITY;

-- ONE LINER: month x process x MP. BGT MONTHLY TGT = sum of daily BGT; EFF % from the totals.
create or replace view V2RETAIL.PULSE.V_SRM_SAMPLING_ONE_LINER as
select
  ENTRY_MONTH, PROCESS, MP_NAME,
  count(*)                                              as DAYS,
  sum(BGT_QTY)                                          as BGT_MONTHLY_TGT,
  sum(ACT_QTY)                                          as ACT_DONE_QTY,
  iff(sum(BGT_QTY) > 0, round(sum(ACT_QTY) / sum(BGT_QTY) * 100, 2), null) as EFF_PCT,
  sum(STYLE_COUNT)                                      as STYLES_DONE,
  max(LOADED_AT)                                        as LOADED_AT
from V2RETAIL.BRONZE.SRM_SAMPLING_PRODUCTIVITY
group by ENTRY_MONTH, PROCESS, MP_NAME;

grant select on view V2RETAIL.PULSE.V_SRM_SAMPLING_PRODUCTIVITY to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_SRM_SAMPLING_ONE_LINER to role PULSE_SVC_ROLE;

-- Check after the first push (should equal the SRM page's KPIs for the month):
-- select ENTRY_MONTH, count(*) ROWS_, sum(BGT_QTY), sum(ACT_QTY) from V2RETAIL.BRONZE.SRM_SAMPLING_PRODUCTIVITY group by 1 order by 1;
