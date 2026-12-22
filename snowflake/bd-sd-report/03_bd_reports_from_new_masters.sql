-- =============================================================================================
-- 03_bd_reports_from_new_masters.sql  (17-Dec-2026)
--
-- Why: PAYMENT MASTER.xlsx was moved to 09-MASTER\45- MISC and has not changed since 18-Nov-2026.
--   BD now keeps the figures in SD MASTER.xlsx, ADVANCE RENT MASTER.xlsx and MEASUREMENT MASTER.xlsx
--   (user, 17-Dec: "take from measurement master too also do make dashboard").
-- What: replaces the three report views of 01/02 (same names, so the Pulse masters keep working) and adds
--   PULSE.V_BD_PAYMENT_DASH, the single view behind the BD payment dashboard.
--   PULSE.V_BD_SD_REPORT_SUMMARY is unchanged: it reads V_BD_SD_REPORT_SITE.
-- Sources:
--   SD: SD MASTER.xlsx sheets UPC STR / OPENED STR, read from BRONZE.DEPT_DASHBOARD_RAW BY HEADING NAME.
--     GOLD.BDM_SD_MASTER__UPC_STR / __OPENED_STR are NOT used: their columns are shifted from TOKEN onward
--     (two blank columns and four "PAYMENT DATE" headings), e.g. 1ST SD sits in PAYMENT_DATE and TTL SD AMT is lost.
--     Checked 17-Dec against the sheet's own total row: SD given 16,04,49,488 / 2,36,60,706, SD count 316 / 44.
--   Areas and status: GOLD.BDM_MEASUREMENT_MASTER__OPENED_STR / __UPC_STR (after-measurement area wins over SD MASTER).
--   Rent: GOLD.BDM_SD_MASTER__RENT.   Advance rent: GOLD.BDM_ADVANCE_RENT_MASTER__ADVANCE_RENT (pending) + __DONE.
--   Cancelled sites: as in 01.
-- Rules (assumptions, not confirmed by BD):
--   SD given = TTL SD AMT, SD revised = TTL SD, recovery = given - revised, never negative, only once measured.
--   Advance rent: ADJUSTED AMNT % is a percentage, shown as ADJUSTED_PCT. BALANCE_TO_ADJUST = paid - received back.
-- Nothing in the sheets is corrected; odd lines carry a DATA_NOTE.
-- Undo: run 01 and 02 again with "create or replace"; drop view V2RETAIL.PULSE.V_BD_PAYMENT_DASH.
-- =============================================================================================

create or replace view V2RETAIL.PULSE.V_BD_SD_REPORT_SITE
  comment = 'BD SD report, one line per site (PULSE format + BD manager / zone / state). Sources: SD MASTER.xlsx (UPC STR, OPENED STR, read by heading from BRONZE.DEPT_DASHBOARD_RAW), MEASUREMENT MASTER, CANCELED SITES MASTER. See snowflake/bd-sd-report.'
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
    try_to_double(get(n.CELLS, array_position('MOU RENT'::variant, h.H))::string) MOU_RENT,
    try_to_double(get(n.CELLS, array_position('FINAL MESNT'::variant, h.H))::string) FINAL_MESNT,
    try_to_double(get(n.CELLS, array_position('FNL RENT'::variant, h.H))::string) FNL_RENT,
    try_to_double(get(n.CELLS, array_position('TTL SD AMT'::variant, h.H))::string) SD_GIVEN,
    try_to_double(get(n.CELLS, array_position('SD COUNT'::variant, h.H))::string) SD_COUNT,
    try_to_double(get(n.CELLS, array_position('TTL SD'::variant, h.H))::string) SD_REVISED,
    array_position('TTL SD AMT'::variant, h.H) is null or array_position('TTL SD'::variant, h.H) is null LAYOUT_CHANGED
  from norm n join hdr h on h.SHEET_NAME = n.SHEET_NAME and n.ROW_NUM > h.HDR_ROW
), sd as (
  select s.*, count(*) over (partition by s.CODE) CODE_LINES from sd0 s where s.S_NO is not null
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
         sd.MOU_AREA, coalesce(meas.AFTER_MEASUREMENT_AREA, sd.FINAL_MESNT) AFTER_MEASUREMENT_AREA,
         supp.SUPP_AREA SUPPLEMENTARY_AREA, sd.MOU_RENT, nullif(sd.FNL_RENT, 0) REVISE_RENT,
         sd.SD_GIVEN SD_MOU,
         iff(sd.FINAL_MESNT is not null and sd.SD_REVISED > 0, sd.SD_REVISED, null) SD_REVISE,
         iff(sd.FINAL_MESNT is not null and sd.SD_REVISED > 0, greatest(coalesce(sd.SD_GIVEN, 0) - sd.SD_REVISED, 0), null) RECOVERY,
         meas.MEASUREMENT_STATUS, meas.SUPPLEMENTARY_STATUS, meas.MNGT_SIGN MGMT_SIGN,
         nullif(array_to_string(array_construct_compact(
           iff(sd.LAYOUT_CHANGED, 'SHEET LAYOUT CHANGED', null),
           iff(sd.CODE is null, 'NO STORE CODE', null),
           iff(sd.CODE is not null and sd.CODE_LINES > 1, 'CODE REPEATED IN SHEET', null),
           iff(sd.FNL_RENT between 1 and 999 and sd.FINAL_MESNT > 1000, 'FINAL RENT LOOKS LIKE A RATE', null),
           iff(sd.FINAL_MESNT is null, 'MEASUREMENT PENDING', null),
           iff(sd.FINAL_MESNT is not null and coalesce(sd.SD_COUNT, 0) = 0, 'NO SD COUNT', null),
           iff(sd.MOU_RENT is null, 'NO MOU RENT', null),
           iff(sd.SD_GIVEN is null, 'NO SD AMOUNT', null),
           iff(meas.CODE is null, 'NOT IN MEASUREMENT MASTER', null),
           iff(meas.AFTER_MEASUREMENT_AREA is not null and sd.FINAL_MESNT is not null and abs(meas.AFTER_MEASUREMENT_AREA - sd.FINAL_MESNT) >= 1, 'AREA DIFFERS FROM MEASUREMENT MASTER (SD MASTER ' || to_varchar(sd.FINAL_MESNT) || ')', null),
           iff(cancelled.CODE is not null, 'ALSO IN CANCELLED SITES', null)), '; '), '') DATA_NOTE,
         to_varchar(sd.FILE_MODIFIED, 'DD-MM-YYYY HH24:MI') LAST_REFRESHED
  from sd left join meas on meas.CODE = sd.CODE left join supp on supp.CODE = sd.CODE left join cancelled on cancelled.CODE = sd.CODE
  union all
  select 3, c.ROW_NUM, 'CANCELLED SITES', c.ST_NM, upper(trim(c.ST_CD)), c.RM, c.STATE, agr.MOU_AREA, null, null, agr.MOU_RENT, null,
         try_to_double(to_varchar(c.AMT_GIVEN_TO_LL_TTL)), null,
         greatest(coalesce(try_to_double(to_varchar(c.AMT_GIVEN_TO_LL_TTL)), 0) - coalesce(try_to_double(to_varchar(c.REFUND_AMOUNT)), 0), 0),
         null, null, null,
         iff(agr.CODE is null, 'MOU AREA NOT IN AGREEMENT MASTER', null), c.LAST_REFRESHED
  from V2RETAIL.GOLD.BDM_CANCELED_SITES_MASTER__MASTER_SHEET c left join agr on agr.CODE = upper(trim(c.ST_CD)) where c.SN is not null
)
select row_number() over (order by l.TYPE_ORDER, l.ROW_NUM) SR_NO, l.STORE_TYPE, l.SITE_NAME, l.SITE_CODE, l.BD_MANAGER_NM,
       zone.ZONE_CODE ZONE, l.STATE, l.MOU_AREA, l.AFTER_MEASUREMENT_AREA, l.AFTER_MEASUREMENT_AREA - l.MOU_AREA AREA_DIFF,
       l.MOU_RENT, l.REVISE_RENT, l.REVISE_RENT - l.MOU_RENT RENT_DIFF, l.SD_MOU TTL_SD_AS_PER_MOU_AREA,
       l.SD_REVISE TTL_SD_AS_PER_REVISE_MEASUREMENT_AREA, l.SD_REVISE - l.SD_MOU SD_DIFF, l.RECOVERY RECOVERY_SD_AMOUNT,
       l.SUPPLEMENTARY_AREA, l.MEASUREMENT_STATUS, l.SUPPLEMENTARY_STATUS, l.MGMT_SIGN, l.DATA_NOTE, l.LAST_REFRESHED
from lines l left join zone on zone.STORE_CODE = l.SITE_CODE
order by SR_NO;

create or replace view V2RETAIL.PULSE.V_BD_RENT_REPORT
  comment = 'BD rent report, one line per site (BD manager / zone / state added). Source: SD MASTER.xlsx sheet RENT (GOLD.BDM_SD_MASTER__RENT). See snowflake/bd-sd-report.'
as
with zone as (
  select STORE_CODE, ZONE_CODE from V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY
), r as (
  select r.*, upper(trim(r.ST_CD)) CODE, count(*) over (partition by upper(trim(r.ST_CD))) CODE_LINES
  from V2RETAIL.GOLD.BDM_SD_MASTER__RENT r where r.SR_NO is not null
)
select row_number() over (order by r.ROW_NUM) SR_NO,
       r.SITE_NAME, r.CODE SITE_CODE, r.BD_RM_NAME BD_MANAGER_NM, zone.ZONE_CODE ZONE, r.STATE,
       r.ST_OP_DATE ST_OP_DT, r.MOU_RENT, r.FNL_RENT, r.NO_OF_MNTH,
       r.RENT_TO_BE_PAID, r.RENT_PAID, r.DIFF, r.RENT_STATUS, r.REMARKS,
       nullif(array_to_string(array_construct_compact(
         iff(r.CODE is null, 'NO STORE CODE', null),
         iff(r.CODE is not null and r.CODE_LINES > 1, 'CODE REPEATED IN SHEET', null),
         iff(r.MOU_RENT is null and r.FNL_RENT is null, 'RENT NOT FILLED IN SHEET', null),
         iff(r.BD_RM_NAME is null, 'NO BD MANAGER', null)), '; '), '') DATA_NOTE,
       r.LAST_REFRESHED
from r left join zone on zone.STORE_CODE = r.CODE
order by SR_NO;

create or replace view V2RETAIL.PULSE.V_BD_ADVANCE_RENT_REPORT
  comment = 'BD advance rent report, one line per site (BD manager / zone / state added). Source: ADVANCE RENT MASTER.xlsx sheets ADVANCE RENT (pending) and DONE. See snowflake/bd-sd-report.'
as
with zone as (
  select STORE_CODE, ZONE_CODE from V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY
), a0 as (
  select 1 ORD, 'PENDING' ADJUSTMENT_STATUS, ROW_NUM, SR_NO, RM_NAME, STATE, ST_CD, SITE_NAME, ST_OP_DATE, MOU_RENT, FNL_RENT, NO_OF_MONTH, ADV_RENT_PAID, ADJUSTED_AMNT, ADV_RENT_RECEIVED, REMARKS, LAST_REFRESHED
  from V2RETAIL.GOLD.BDM_ADVANCE_RENT_MASTER__ADVANCE_RENT where SR_NO is not null
  union all
  select 2, 'DONE', ROW_NUM, SR_NO, RM_NAME, STATE, ST_CD, SITE_NAME, ST_OP_DATE, MOU_RENT, FNL_RENT, NO_OF_MONTH, ADV_RENT_PAID, ADJUSTED_AMNT, ADV_RENT_RECEIVED, REMARKS, LAST_REFRESHED
  from V2RETAIL.GOLD.BDM_ADVANCE_RENT_MASTER__DONE where SR_NO is not null
), a as (
  select a0.*, upper(trim(ST_CD)) CODE, count(*) over (partition by upper(trim(ST_CD))) CODE_LINES from a0
)
select row_number() over (order by a.ORD, a.ROW_NUM) SR_NO,
       a.SITE_NAME, a.CODE SITE_CODE, trim(a.RM_NAME) BD_MANAGER_NM, zone.ZONE_CODE ZONE, trim(a.STATE) STATE,
       a.ST_OP_DATE ST_OP_DT, a.MOU_RENT, nullif(a.FNL_RENT, 0) FNL_RENT,
       a.ADV_RENT_PAID TTL_ADV_RENT_PAID, a.NO_OF_MONTH NO_OF_MNTH,
       round(a.ADJUSTED_AMNT * 100, 2) ADJUSTED_PCT, a.ADV_RENT_RECEIVED RECEIVED_BACK,
       iff(a.ADV_RENT_PAID is null, null, greatest(a.ADV_RENT_PAID - coalesce(a.ADV_RENT_RECEIVED, 0), 0)) BALANCE_TO_ADJUST,
       a.ADJUSTMENT_STATUS, a.REMARKS,
       nullif(array_to_string(array_construct_compact(
         iff(a.CODE is null, 'NO STORE CODE', null),
         iff(a.CODE is not null and a.CODE_LINES > 1, 'CODE REPEATED IN SHEET', null),
         iff(a.ADV_RENT_PAID is null, 'NO ADVANCE AMOUNT IN SHEET', null),
         iff(a.ADJUSTMENT_STATUS = 'DONE' and coalesce(a.ADV_RENT_RECEIVED, 0) < coalesce(a.ADV_RENT_PAID, 0), 'IN DONE SHEET BUT RECEIVED IS LESS THAN PAID', null),
         iff(a.FNL_RENT = 0, 'NO FINAL RENT', null)), '; '), '') DATA_NOTE,
       a.LAST_REFRESHED
from a left join zone on zone.STORE_CODE = a.CODE
order by SR_NO;

create view if not exists V2RETAIL.PULSE.V_BD_PAYMENT_DASH
  comment = 'One line per site per section (SD / ADVANCE RENT / RENT) for the BD payment dashboard on V2Pulse. Built only from V_BD_SD_REPORT_SITE, V_BD_ADVANCE_RENT_REPORT and V_BD_RENT_REPORT, so the dashboard always matches those reports. See snowflake/bd-sd-report.'
as
select 'SD' SECTION, s.STORE_TYPE, s.SITE_CODE, s.SITE_NAME, s.BD_MANAGER_NM, s.ZONE, s.STATE,
       coalesce(s.MEASUREMENT_STATUS, iff(s.STORE_TYPE = 'CANCELLED SITES', 'CANCELLED', 'NOT IN MEASUREMENT MASTER')) STATUS,
       iff(s.DATA_NOTE is null, 'OK', 'CHECK') DATA_CHECK, s.DATA_NOTE,
       s.SITE_CODE SD_SITE_CODE, s.MOU_AREA, s.AFTER_MEASUREMENT_AREA, s.AREA_DIFF, s.MOU_RENT, s.REVISE_RENT,
       s.TTL_SD_AS_PER_MOU_AREA SD_GIVEN, s.TTL_SD_AS_PER_REVISE_MEASUREMENT_AREA SD_REVISED, s.RECOVERY_SD_AMOUNT SD_RECOVERY,
       iff(s.RECOVERY_SD_AMOUNT > 0, s.SITE_CODE, null) SD_RECOVERY_SITE_CODE,
       iff(s.STORE_TYPE <> 'CANCELLED SITES' and s.AFTER_MEASUREMENT_AREA is null, s.SITE_CODE, null) MEASUREMENT_PENDING_SITE_CODE,
       null::varchar ADV_SITE_CODE, null::float ADV_PAID, null::float ADV_RECEIVED, null::float ADV_BALANCE,
       null::varchar RENT_SITE_CODE, null::float RENT_TO_BE_PAID, null::float RENT_PAID
from V2RETAIL.PULSE.V_BD_SD_REPORT_SITE s
union all
select 'ADVANCE RENT', 'ADVANCE RENT', a.SITE_CODE, a.SITE_NAME, a.BD_MANAGER_NM, a.ZONE, a.STATE,
       a.ADJUSTMENT_STATUS, iff(a.DATA_NOTE is null, 'OK', 'CHECK'), a.DATA_NOTE,
       null, null, null, null, a.MOU_RENT, a.FNL_RENT, null, null, null, null, null,
       a.SITE_CODE, a.TTL_ADV_RENT_PAID, a.RECEIVED_BACK, iff(a.ADJUSTMENT_STATUS = 'PENDING', a.BALANCE_TO_ADJUST, 0),
       null, null, null
from V2RETAIL.PULSE.V_BD_ADVANCE_RENT_REPORT a
union all
select 'RENT', 'RENT', r.SITE_CODE, r.SITE_NAME, r.BD_MANAGER_NM, r.ZONE, r.STATE,
       coalesce(r.RENT_STATUS, 'NOT FILLED'), iff(r.DATA_NOTE is null, 'OK', 'CHECK'), r.DATA_NOTE,
       null, null, null, null, r.MOU_RENT, r.FNL_RENT, null, null, null, null, null,
       null, null, null, null,
       r.SITE_CODE, r.RENT_TO_BE_PAID, r.RENT_PAID
from V2RETAIL.PULSE.V_BD_RENT_REPORT r;
