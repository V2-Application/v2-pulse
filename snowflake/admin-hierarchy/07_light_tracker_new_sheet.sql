-- 07  Light Tracker view: read the latest Light upload, old sheet "MAIN" or new sheet "LIGHT".   11-Dec-2026.
-- APPLIED 12-Dec-2026 ~11:30 IST on the user's go-ahead ("Apply 07 now"), right after the catch-up load
--   (11:24 IST) left the old view empty (the 18-Nov MAIN upload was replaced in the app, so only the 10-Dec
--   LIGHT upload is in Snowflake). Seen after: view 444 stores, total 431419; VW_EQUIP_STORE LIGHT DEC-26
--   444 stores, qty 431419. Dhyanu / Shubham to be informed (no prior approval).
--
-- Why: Harsh Yadav uploaded a new LIGHT TRACKER in the UR Admin app on 10-Dec-2026 15:43 IST
--   (file "LIGHT MASTER.xlsx", sheet "LIGHT", 446 rows, total TTL_LIGHT 4,31,419). The current view only
--   reads sheet "MAIN" (the 18-Nov upload, total 2,49,850), so the dashboard would never show his file.
--
-- What changes:
--   1. Reads ONLY the latest Light upload (by UPLOADED_AT_IST), whatever its sheet name. Old view read every
--      "MAIN" upload in the group.
--   2. Column positions depend on the sheet:
--        sheet MAIN  (18-Nov): S_NO, ST_NAME, SITE_CODE, R_ADMINS, ... TTL_LIGHT, type columns   (unchanged)
--        sheet LIGHT (10-Dec): 0 ST-NM, 2 ST-CD, 3 OP-DT, 5 AREA, 6 TERITORY, 8 R.ADMIN, 10 TTL_LIGHT
--      Output column names stay the same, so VW_EQUIP_STORE (05) needs no change. The new file has no
--      light-type breakdown: CFL_LIGHT .. TUBE_LIGHT come out NULL for it.
--   3. The new file's 2 total rows have no ST-CD; VW_EQUIP_STORE already skips rows without a valid code.
--
-- Before running, CHECK (after the loader run):
--   select UPLOAD_ID, TITLE, SHEET_NAME, GROUP_ID, UPLOADED_AT_IST, ROW_COUNT
--   from V2RETAIL.SILVER.VW_RTG_UPLOAD_LIST where TITLE ilike '%LIGHT TRACKER%' order by UPLOADED_AT_IST desc;
--   Expect the 10-Dec upload (sheet LIGHT) on top. If its GROUP_ID is not 69a20fab-..., the TITLE filter
--   below still picks it.

create or replace view V2RETAIL.PULSE.V_UR_ADMIN_LIGHT_TRACKER__MAIN
comment = 'ADMIN master upload LIGHT TRACKER - latest upload only; sheet MAIN (18-Nov layout) or LIGHT (10-Dec layout). 07, 11-Dec-2026'
as
with latest as (
  select UPLOAD_ID, SHEET_NAME
  from V2RETAIL.SILVER.VW_RTG_UPLOAD_LIST
  where (GROUP_ID = '69a20fab-1233-4c30-b255-aa72e4b6bafb' or upper(TITLE) = 'LIGHT TRACKER')
    and SHEET_NAME in ('MAIN', 'LIGHT')
  qualify row_number() over (order by UPLOADED_AT_IST desc, LOADED_AT desc) = 1
)
select
  case when l.SHEET_NAME = 'MAIN' then r.ROW_DATA[0]::varchar end                       as S_NO,
  r.ROW_DATA[case when l.SHEET_NAME = 'MAIN' then 1 else 0 end]::varchar                as ST_NAME,
  r.ROW_DATA[2]::varchar                                                                 as SITE_CODE,
  r.ROW_DATA[case when l.SHEET_NAME = 'MAIN' then 3 else 8 end]::varchar                as R_ADMINS,
  case when l.SHEET_NAME = 'MAIN' then r.ROW_DATA[4]::varchar end                       as SQ_FT,
  r.ROW_DATA[case when l.SHEET_NAME = 'MAIN' then 5 else 6 end]::varchar                as CLUSTER,
  r.ROW_DATA[case when l.SHEET_NAME = 'MAIN' then 6 else 5 end]::varchar                as ZONE,
  case when l.SHEET_NAME = 'MAIN' then r.ROW_DATA[7]::varchar end                       as C8,
  r.ROW_DATA[case when l.SHEET_NAME = 'MAIN' then 8 else 3 end]::varchar                as OP_DT,
  case when l.SHEET_NAME = 'MAIN' then r.ROW_DATA[9]::varchar end                       as AGEING,
  r.ROW_DATA[10]::varchar                                                                as TTL_LIGHT,
  case when l.SHEET_NAME = 'MAIN' then r.ROW_DATA[11]::varchar end                      as C12,
  case when l.SHEET_NAME = 'MAIN' then r.ROW_DATA[12]::varchar end                      as CFL_LIGHT,
  case when l.SHEET_NAME = 'MAIN' then r.ROW_DATA[13]::varchar end                      as COB_DWN_LIGHT,
  case when l.SHEET_NAME = 'MAIN' then r.ROW_DATA[14]::varchar end                      as LED_LIGHT,
  case when l.SHEET_NAME = 'MAIN' then r.ROW_DATA[15]::varchar end                      as LIGHT2_2,
  case when l.SHEET_NAME = 'MAIN' then r.ROW_DATA[16]::varchar end                      as LINEAR_LIGHT,
  case when l.SHEET_NAME = 'MAIN' then r.ROW_DATA[17]::varchar end                      as METAL_LIGHT,
  case when l.SHEET_NAME = 'MAIN' then r.ROW_DATA[18]::varchar end                      as ROUND_LIGHT,
  case when l.SHEET_NAME = 'MAIN' then r.ROW_DATA[19]::varchar end                      as TRACK_LIGHT,
  case when l.SHEET_NAME = 'MAIN' then r.ROW_DATA[20]::varchar end                      as TUBE_LIGHT,
  r.ROW_NO                                                                               as ROW_NO,
  r.UPLOADED_AT_IST                                                                      as UPLOADED_AT,
  r.LOADED_AT                                                                            as LAST_REFRESHED
from V2RETAIL.SILVER.VW_RTG_UPLOAD_ROWS r
join latest l on l.UPLOAD_ID = r.UPLOAD_ID
where r.ROW_NO > 1
  and array_to_string(r.ROW_DATA, '') <> ''
order by r.ROW_NO;

-- Check after applying (expect: 444 stores, total 431419; HJ08 = 1323, HB05 = 2069):
-- select count(distinct upper(trim(SITE_CODE))) stores,
--        sum(try_to_number(replace(TTL_LIGHT, ',', ''))) total,
--        max(iff(upper(trim(SITE_CODE)) = 'HJ08', TTL_LIGHT, null)) hj08,
--        max(iff(upper(trim(SITE_CODE)) = 'HB05', TTL_LIGHT, null)) hb05
-- from V2RETAIL.PULSE.V_UR_ADMIN_LIGHT_TRACKER__MAIN
-- where regexp_like(trim(SITE_CODE), '^[A-Za-z0-9]{3,6}$');
-- Dashboard shows the new total after the next hourly refresh (hh:05).

-- Undo (the definition before 07):
-- create or replace view V2RETAIL.PULSE.V_UR_ADMIN_LIGHT_TRACKER__MAIN(
--   S_NO, ST_NAME, SITE_CODE, R_ADMINS, SQ_FT, CLUSTER, ZONE, C8, OP_DT, AGEING, TTL_LIGHT, C12, CFL_LIGHT,
--   COB_DWN_LIGHT, LED_LIGHT, LIGHT2_2, LINEAR_LIGHT, METAL_LIGHT, ROUND_LIGHT, TRACK_LIGHT, TUBE_LIGHT,
--   ROW_NO, UPLOADED_AT, LAST_REFRESHED)
-- comment = 'ADMIN master upload "LIGHT TRACKER.xlsx", sheet "MAIN" (Add Report / Master); header rows 1 (0 = column labels)'
-- as select r.ROW_DATA[0]::varchar, r.ROW_DATA[1]::varchar, r.ROW_DATA[2]::varchar, r.ROW_DATA[3]::varchar,
--   r.ROW_DATA[4]::varchar, r.ROW_DATA[5]::varchar, r.ROW_DATA[6]::varchar, r.ROW_DATA[7]::varchar,
--   r.ROW_DATA[8]::varchar, r.ROW_DATA[9]::varchar, r.ROW_DATA[10]::varchar, r.ROW_DATA[11]::varchar,
--   r.ROW_DATA[12]::varchar, r.ROW_DATA[13]::varchar, r.ROW_DATA[14]::varchar, r.ROW_DATA[15]::varchar,
--   r.ROW_DATA[16]::varchar, r.ROW_DATA[17]::varchar, r.ROW_DATA[18]::varchar, r.ROW_DATA[19]::varchar,
--   r.ROW_DATA[20]::varchar, r.ROW_NO, r.UPLOADED_AT_IST, r.LOADED_AT
-- from V2RETAIL.SILVER.VW_RTG_UPLOAD_ROWS r
-- where r.UPLOAD_ID in (select UPLOAD_ID from V2RETAIL.SILVER.VW_RTG_UPLOAD_LIST
--                       where GROUP_ID = '69a20fab-1233-4c30-b255-aa72e4b6bafb' and SHEET_NAME = 'MAIN')
--   and r.ROW_NO > 1 and array_to_string(r.ROW_DATA, '') <> ''
-- order by r.ROW_NO;
