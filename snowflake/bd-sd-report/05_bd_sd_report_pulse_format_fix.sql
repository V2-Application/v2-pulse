-- 05: V_BD_SD_REPORT_SITE fixed to match PULSE -FORMAT-UPDATES.xlsx (applied 21-Dec-2026, live in V2RETAIL.PULSE).
-- Supersedes the V_BD_SD_REPORT_SITE definition in 03_bd_reports_from_new_masters.sql.
-- Keeps every existing column, name and order (V2Pulse, V_BD_SD_REPORT_SUMMARY and V_BD_PAYMENT_DASH read it);
-- new columns are appended at the end.
--   1. TTL SD PAID = 1ST + 2ND + 3RD + 4TH SD (token excluded), not the sheet's "TTL SD AMT".
--      TTL_SD_AS_PER_MOU_AREA (shown as SD GIVEN on the payment dashboard) now carries this paid amount too.
--   2. One area per row: SD MASTER's FINAL MESNT for area, revise rent and SD; Measurement Master's
--      area moves to new column MEASUREMENT_MASTER_AREA (the mismatch is in PULSE.V_BD_SD_AREA_GAP).
--   3. REVISE RENT = PSF RENT x area; TTL SD AS PER REVISE RENT = PSF RENT x area x SD COUNT
--      (falls back to the sheet's FNL RENT / TTL SD when PSF RENT is blank).
--   4. New columns: PSF_RENT, SD_COUNT, TTL_SD_PAID, MEASUREMENT_MASTER_AREA.
-- Unchanged: SD_DIFF = revised - paid (negative = recovery), RECOVERY = max(paid - revised, 0),
--   CANCELLED SITES block, DATA_NOTE checks, ZONE / BD manager / status columns.

create or replace view V2RETAIL.PULSE.V_BD_SD_REPORT_SITE
comment = 'BD SD report, one line per site in PULSE-FORMAT (+ BD manager / zone / state). TTL SD PAID = 1ST-4TH SD; area, revise rent and SD all from SD MASTER (Measurement Master area in MEASUREMENT_MASTER_AREA, mismatches in V_BD_SD_AREA_GAP). Sources: SD MASTER.xlsx (UPC STR, OPENED STR, read by heading from BRONZE.DEPT_DASHBOARD_RAW), MEASUREMENT MASTER, CANCELED SITES MASTER. See snowflake/bd-sd-report. Fixed 2026-12-21.'
as
with latest as (
  select SHEET_NAME, ROW_NUM, CELLS, LOADED_AT, FILE_MODIFIED
  from V2RETAIL.BRONZE.DEPT_DASHBOARD_RAW
  where FILE_NAME = 'SD MASTER.xlsx' and upper(FILE_PATH) like '%09-MASTER%49- SD MASTER%'
  qualify dense_rank() over (order by SNAPSHOT_DATE desc, FILE_MODIFIED desc) = 1
), raw as (
  select * from latest qualify row_number() over (partition by SHEET_NAME, ROW_NUM order by LOADED_AT desc) = 1
), norm as (
  select SHEET_NAME, ROW_NUM, CELLS, FILE_MODIFIED, transform(CELLS, c -> upper(trim(c::string))) H
  from raw where SHEET_NAME in ('OPENED STR', 'UPC STR')
), hdr as (
  select SHEET_NAME, ROW_NUM HDR_ROW, H from norm where array_contains('ST CD'::variant, H)
  qualify row_number() over (partition by SHEET_NAME order by ROW_NUM) = 1
), sd0 as (
  select n.SHEET_NAME, n.ROW_NUM, n.FILE_MODIFIED,
    try_to_double(get(n.CELLS, array_position('S NO'::variant, h.H))::string) S_NO,
    trim(get(n.CELLS, array_position('BD RM NAME'::variant, h.H))::string) BD_RM_NAME,
    trim(get(n.CELLS, array_position('STATE'::variant, h.H))::string) STATE,
    upper(trim(get(n.CELLS, array_position('ST CD'::variant, h.H))::string)) CODE,
    trim(get(n.CELLS, array_position('SITE NAME'::variant, h.H))::string) SITE_NAME,
    try_to_double(get(n.CELLS, array_position('MOU AREA'::variant, h.H))::string) MOU_AREA,
    try_to_double(get(n.CELLS, array_position('PSF RENT'::variant, h.H))::string) PSF_RENT,
    try_to_double(get(n.CELLS, array_position('MOU RENT'::variant, h.H))::string) MOU_RENT,
    try_to_double(get(n.CELLS, array_position('FINAL MESNT'::variant, h.H))::string) FINAL_MESNT,
    try_to_double(get(n.CELLS, array_position('FNL RENT'::variant, h.H))::string) FNL_RENT,
    try_to_double(get(n.CELLS, array_position('1ST SD'::variant, h.H))::string) SD1,
    try_to_double(get(n.CELLS, array_position('2ND SD'::variant, h.H))::string) SD2,
    try_to_double(get(n.CELLS, array_position('3RD SD'::variant, h.H))::string) SD3,
    try_to_double(get(n.CELLS, array_position('4TH SD'::variant, h.H))::string) SD4,
    try_to_double(get(n.CELLS, array_position('SD COUNT'::variant, h.H))::string) SD_COUNT,
    try_to_double(get(n.CELLS, array_position('TTL SD'::variant, h.H))::string) SD_REVISED_SHEET,
    array_position('1ST SD'::variant, h.H) is null or array_position('PSF RENT'::variant, h.H) is null
      or array_position('SD COUNT'::variant, h.H) is null LAYOUT_CHANGED
  from norm n join hdr h on h.SHEET_NAME = n.SHEET_NAME and n.ROW_NUM > h.HDR_ROW
), sd as (
  select s.*,
         iff(coalesce(s.SD1, s.SD2, s.SD3, s.SD4) is null, null,
             coalesce(s.SD1, 0) + coalesce(s.SD2, 0) + coalesce(s.SD3, 0) + coalesce(s.SD4, 0)) SD_PAID,
         coalesce(s.PSF_RENT * s.FINAL_MESNT, nullif(s.FNL_RENT, 0)) REV_RENT,
         iff(s.FINAL_MESNT is not null and coalesce(s.SD_COUNT, 0) > 0,
             coalesce(s.PSF_RENT * s.FINAL_MESNT * s.SD_COUNT, nullif(s.SD_REVISED_SHEET, 0)), null) SD_REV,
         count(*) over (partition by s.CODE) CODE_LINES
  from sd0 s where s.S_NO is not null
), mm as (
  select upper(trim(ST_CD)) CODE, MOU_AREA, AFTER_MEASUREMENT_AREA, MEASUREMENT_STATUS, to_varchar(SUPPLEMENTARY_STATUS) SUPPLEMENTARY_STATUS, to_varchar(MNGT_SIGN) MNGT_SIGN
  from V2RETAIL.GOLD.BDM_MEASUREMENT_MASTER__OPENED_STR where ST_CD is not null
  union all
  select upper(trim(ST_CD)), MOU_AREA, AFTER_MEASUREMENT_AREA, MEASUREMENT_STATUS, to_varchar(SUPPLEMENTARY_SENT_TO_LL), to_varchar(MNGT_SIGN)
  from V2RETAIL.GOLD.BDM_MEASUREMENT_MASTER__UPC_STR where ST_CD is not null
), meas as (
  select * from mm qualify row_number() over (partition by CODE order by AFTER_MEASUREMENT_AREA desc nulls last) = 1
), zone as (
  select STORE_CODE, ZONE_CODE from V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY
), supp as (
  select upper(trim(ST_CD)) CODE, max(try_to_double(to_varchar(FINAL_AREA))) SUPP_AREA
  from V2RETAIL.GOLD.BDM_SUPPLEMENTARY_MASTER__DONE where ST_CD is not null group by 1
), agr as (
  select upper(trim(SITE_CODE)) CODE, max(try_to_double(to_varchar(TTL_MOU_AREA))) MOU_AREA, max(try_to_double(to_varchar(MOU_TOTAL_RENT))) MOU_RENT
  from V2RETAIL.GOLD.BDM_AGREEMENT_MASTER__CANCEL where SITE_CODE is not null group by 1
), cancelled as (
  select distinct upper(trim(ST_CD)) CODE from V2RETAIL.GOLD.BDM_CANCELED_SITES_MASTER__MASTER_SHEET where SN is not null
), lines as (
  select iff(sd.SHEET_NAME = 'OPENED STR', 2, 1) TYPE_ORDER, sd.ROW_NUM,
         iff(sd.SHEET_NAME = 'OPENED STR', 'OPENED', 'UPC') STORE_TYPE,
         sd.SITE_NAME, sd.CODE SITE_CODE, sd.BD_RM_NAME BD_MANAGER_NM, sd.STATE,
         sd.MOU_AREA, sd.FINAL_MESNT AFTER_MEASUREMENT_AREA,
         supp.SUPP_AREA SUPPLEMENTARY_AREA, sd.MOU_RENT, sd.REV_RENT REVISE_RENT,
         sd.SD_PAID, sd.SD_REV SD_REVISE,
         iff(sd.SD_REV is not null, greatest(coalesce(sd.SD_PAID, 0) - sd.SD_REV, 0), null) RECOVERY,
         meas.MEASUREMENT_STATUS, meas.SUPPLEMENTARY_STATUS, meas.MNGT_SIGN MGMT_SIGN,
         nullif(array_to_string(array_construct_compact(
           iff(sd.LAYOUT_CHANGED, 'SHEET LAYOUT CHANGED', null),
           iff(sd.CODE is null, 'NO STORE CODE', null),
           iff(sd.CODE is not null and sd.CODE_LINES > 1, 'CODE REPEATED IN SHEET', null),
           iff(sd.FNL_RENT between 1 and 999 and sd.FINAL_MESNT > 1000, 'FINAL RENT LOOKS LIKE A RATE', null),
           iff(sd.FINAL_MESNT is null, 'MEASUREMENT PENDING', null),
           iff(sd.FINAL_MESNT is not null and coalesce(sd.SD_COUNT, 0) = 0, 'NO SD COUNT', null),
           iff(sd.PSF_RENT is null, 'NO PSF RENT', null),
           iff(sd.MOU_RENT is null, 'NO MOU RENT', null),
           iff(sd.SD_PAID is null, 'NO SD PAID', null),
           iff(meas.CODE is null, 'NOT IN MEASUREMENT MASTER', null),
           iff(meas.AFTER_MEASUREMENT_AREA is not null and sd.FINAL_MESNT is not null and abs(meas.AFTER_MEASUREMENT_AREA - sd.FINAL_MESNT) >= 1,
               'AREA DIFFERS FROM MEASUREMENT MASTER (' || to_varchar(meas.AFTER_MEASUREMENT_AREA) || ')', null),
           iff(cancelled.CODE is not null, 'ALSO IN CANCELLED SITES', null)), '; '), '') DATA_NOTE,
         to_varchar(sd.FILE_MODIFIED, 'DD-MM-YYYY HH24:MI') LAST_REFRESHED,
         sd.PSF_RENT, sd.SD_COUNT, meas.AFTER_MEASUREMENT_AREA MEASUREMENT_MASTER_AREA
  from sd left join meas on meas.CODE = sd.CODE left join supp on supp.CODE = sd.CODE left join cancelled on cancelled.CODE = sd.CODE
  union all
  select 3, c.ROW_NUM, 'CANCELLED SITES', c.ST_NM, upper(trim(c.ST_CD)), c.RM, c.STATE, agr.MOU_AREA, null, null, agr.MOU_RENT, null,
         try_to_double(to_varchar(c.AMT_GIVEN_TO_LL_TTL)), null,
         greatest(coalesce(try_to_double(to_varchar(c.AMT_GIVEN_TO_LL_TTL)), 0) - coalesce(try_to_double(to_varchar(c.REFUND_AMOUNT)), 0), 0),
         null, null, null,
         iff(agr.CODE is null, 'MOU AREA NOT IN AGREEMENT MASTER', null), c.LAST_REFRESHED,
         round(agr.MOU_RENT / nullif(agr.MOU_AREA, 0), 2), null, null
  from V2RETAIL.GOLD.BDM_CANCELED_SITES_MASTER__MASTER_SHEET c left join agr on agr.CODE = upper(trim(c.ST_CD)) where c.SN is not null
)
select row_number() over (order by l.TYPE_ORDER, l.ROW_NUM) SR_NO, l.STORE_TYPE, l.SITE_NAME, l.SITE_CODE, l.BD_MANAGER_NM,
       zone.ZONE_CODE ZONE, l.STATE, l.MOU_AREA, l.AFTER_MEASUREMENT_AREA, l.AFTER_MEASUREMENT_AREA - l.MOU_AREA AREA_DIFF,
       l.MOU_RENT, l.REVISE_RENT, l.REVISE_RENT - l.MOU_RENT RENT_DIFF, l.SD_PAID TTL_SD_AS_PER_MOU_AREA,
       l.SD_REVISE TTL_SD_AS_PER_REVISE_MEASUREMENT_AREA, l.SD_REVISE - l.SD_PAID SD_DIFF, l.RECOVERY RECOVERY_SD_AMOUNT,
       l.SUPPLEMENTARY_AREA, l.MEASUREMENT_STATUS, l.SUPPLEMENTARY_STATUS, l.MGMT_SIGN, l.DATA_NOTE, l.LAST_REFRESHED,
       l.PSF_RENT, l.SD_COUNT, l.SD_PAID TTL_SD_PAID, l.MEASUREMENT_MASTER_AREA
from lines l left join zone on zone.STORE_CODE = l.SITE_CODE
order by SR_NO;
